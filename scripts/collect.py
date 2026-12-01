"""Collecte des dossiers parlementaires et des nouveaux textes du Sénat."""

import csv
import io
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile

ASSEMBLEE = "Assemblée nationale — dossiers"
SENAT = "Sénat — dossiers"
RSS = "Sénat — derniers textes"

ASSEMBLEE_URL = (
    "https://data.assemblee-nationale.fr/static/openData/repository/17/"
    "loi/dossiers_legislatifs/Dossiers_Legislatifs.json.zip"
)
SENAT_URL = "https://data.senat.fr/data/dosleg/dossiers-legislatifs.csv"
RSS_URL = "https://www.senat.fr/rss/textes.rss"
DEBUT_LEGISLATURE = "2024-07-18"
MAX_DOWNLOAD = 64 * 1024 * 1024

THEMES = {'Finances locales':r'finances|fiscal|budget|dmto|fctva|cpeb|dotation|collectivites', 'Autonomie et handicap':r'autonomie|handicap|dependance|grand age|ehpad|\bapa\b|\bpch\b', 'Protection de l’enfance':r'enfance|mineurs|assistants familiaux|aide sociale', 'Insertion':r'insertion|\brsa\b|pauvrete|solidarite', 'Territoires':r'departement|decentralisation|territorial|rural|college|route|mobilite|sdis|logement|habitat'}


def fold(text):
    return "".join(
        char for char in unicodedata.normalize("NFD", text.lower())
        if unicodedata.category(char) != "Mn"
    )


def classify(title, procedure=""):
    budget = re.search(
        r"loi (?:de financement (?:rectificative )?de la securite soc|de finances)"
        r"|\bplfss\b|\bplf\b",
        fold(f"{title} {procedure}"),
    )
    themes = [name for name, pattern in THEMES.items() if re.search(pattern, fold(title))]
    return ("budget" if budget else "laws"), themes


def make_row(title, url, source, date, procedure=""):
    category, themes = classify(title, procedure)
    if themes or category == "budget":
        return dict(title=title, url=url, source=source, date=date, category=category, themes=themes)
    return None


def senat_url(value, path_prefix):
    parts = urlsplit(urljoin("https://www.senat.fr/", value.strip()))
    if (
        parts.scheme in {"http", "https"}
        and parts.netloc in {"www.senat.fr", "senat.fr"}
        and parts.path.startswith(path_prefix)
        and parts.path.endswith(".html")
    ):
        return urlunsplit(("https", "www.senat.fr", parts.path, "", ""))
    return ""


def dated_deposits(container):
    acts = (container or {}).get("acteLegislatif") or []
    if isinstance(acts, dict):
        acts = [acts]
    for act in acts:
        if act.get("@xsi:type") == "DepotInitiative_Type" and act.get("dateActe"):
            yield datetime.fromisoformat(act["dateActe"]).date().isoformat()
        yield from dated_deposits(act.get("actesLegislatifs"))


def parse_assemblee(raw):
    rows = []
    with ZipFile(io.BytesIO(raw)) as archive:
        members = [
            name for name in archive.namelist()
            if name.startswith("json/dossierParlementaire/") and name.endswith(".json")
        ]
        if not members:
            raise ValueError("Aucun dossier parlementaire dans l’archive")
        for name in members:
            dossier = json.loads(archive.read(name))["dossierParlementaire"]
            procedure = (dossier.get("procedureParlementaire") or {}).get("libelle") or ""
            if not fold(procedure).startswith(("projet ", "proposition ")):
                continue
            titles = dossier.get("titreDossier") or {}
            title = (titles.get("titre") or "").strip()
            slug = titles.get("titreChemin") or dossier.get("uid") or ""
            legislature = dossier.get("legislature") or ""
            if not title or not re.fullmatch(r"[a-zA-Z0-9_-]+", slug) or not legislature.isdecimal():
                continue
            date = min(dated_deposits(dossier.get("actesLegislatifs")), default="")
            url = f"https://www.assemblee-nationale.fr/dyn/{legislature}/dossiers/{slug}"
            row = make_row(title, url, ASSEMBLEE, date, procedure)
            if row:
                rows.append(row)
    return rows


def parse_senat(raw):
    try:
        data = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        data = raw.decode("iso-8859-15")
    reader = csv.DictReader(io.StringIO(data, newline=""), delimiter=";", strict=True)
    required = {"Titre", "Type de dossier", "Date initiale", "URL du dossier"}
    if not required.issubset(reader.fieldnames or ()):
        raise ValueError("Colonnes DOSLEG manquantes")
    rows = []
    for dossier in reader:
        if None in dossier or any(dossier[key] is None for key in required):
            raise ValueError(f"Ligne DOSLEG incomplète à la ligne {reader.line_num}")
        title = dossier["Titre"].strip()
        procedure = dossier["Type de dossier"].strip()
        if not title or not procedure.startswith(("projet de loi", "proposition de loi")):
            continue
        initial_date = dossier["Date initiale"].strip()
        if not initial_date:
            continue
        date = datetime.strptime(initial_date, "%d/%m/%Y").date().isoformat()
        url = senat_url(dossier["URL du dossier"], "/dossier-legislatif/")
        if date >= DEBUT_LEGISLATURE and url:
            row = make_row(title, url, SENAT, date, procedure)
            if row:
                rows.append(row)
    return rows


def parse_feed(raw, source=RSS, base=RSS_URL):
    root = ET.fromstring(raw)
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError("Flux RSS invalide")
    rows = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        url = senat_url(urljoin(base, link), "/leg/")
        if not title or not url:
            continue
        try:
            date = parsedate_to_datetime(item.findtext("pubDate")).date().isoformat()
        except (ValueError, TypeError):
            date = ""
        row = make_row(title, url, source, date)
        if row:
            rows.append(row)
    return rows


SOURCES = (
    (ASSEMBLEE, ASSEMBLEE_URL, parse_assemblee),
    (SENAT, SENAT_URL, parse_senat),
    (RSS, RSS_URL, parse_feed),
)


def download(url):
    request = Request(url, headers={"User-Agent": "Observatoire-legislatif/0.2"})
    with urlopen(request, timeout=60) as response:
        raw = response.read(MAX_DOWNLOAD + 1)
    if len(raw) > MAX_DOWNLOAD:
        raise ValueError("Export trop volumineux")
    return raw


def collect(previous, fetch=download):
    items = {row["url"]: row for row in previous["items"]}
    errors = []
    for source, url, parse in SOURCES:
        try:
            rows = parse(fetch(url))
        except Exception as error:
            errors.append(f"{source}: {type(error).__name__}")
            continue
        items.update((row["url"], row) for row in rows)
    success = len(errors) < len(SOURCES)
    updated = datetime.now(timezone.utc).isoformat(timespec="minutes") if success else previous["updated"]
    ordered = sorted(items.values(), key=lambda row: (row["date"], row["url"]), reverse=True)
    return dict(updated=updated, items=ordered, errors=errors), success


def main():
    path = Path(__file__).resolve().parents[1] / "docs/data.json"
    previous = json.loads(path.read_text(encoding="utf-8"))
    data, success = collect(previous)
    with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as file:
        temporary = Path(file.name)
        try:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.write("\n")
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    for error in data["errors"]:
        print(error)
    if not success:
        raise SystemExit("Aucune source récupérée ; les données existantes sont conservées.")


if __name__ == "__main__":
    main()
