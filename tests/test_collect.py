import io
import json
import unittest
from zipfile import ZipFile

from scripts import collect


def archive(dossiers):
    raw = io.BytesIO()
    with ZipFile(raw, "w") as zipped:
        zipped.writestr("json/document/texte.json", "{}")
        for index, dossier in enumerate(dossiers):
            zipped.writestr(
                f"json/dossierParlementaire/{index}.json",
                json.dumps({"dossierParlementaire": dossier}),
            )
    return raw.getvalue()


class CollectTest(unittest.TestCase):
    def test_assemblee_nested_deposits_and_budget_procedure(self):
        dossier = {
            "uid": "DLR5L17N123",
            "legislature": "17",
            "titreDossier": {"titre": "Pour 2026", "titreChemin": None},
            "procedureParlementaire": {"libelle": "Projet de loi de finances de l’année"},
            "actesLegislatifs": {"acteLegislatif": {
                "dateActe": "2025-01-01",
                "actesLegislatifs": {"acteLegislatif": [
                    {"@xsi:type": "DepotInitiative_Type", "dateActe": "2025-11-02T00:00:00+01:00"},
                    {"@xsi:type": "DepotInitiative_Type", "dateActe": "2025-10-14T00:00:00+02:00"},
                ]},
            }},
        }
        report = {
            **dossier,
            "titreDossier": {"titre": "Finances des collectivités"},
            "procedureParlementaire": {"libelle": "Rapport d'information"},
        }
        row, = collect.parse_assemblee(archive([dossier, report]))
        self.assertEqual(row["category"], "budget")
        self.assertEqual(row["date"], "2025-10-14")
        self.assertEqual(row["url"], "https://www.assemblee-nationale.fr/dyn/17/dossiers/DLR5L17N123")

    def test_assemblee_rejects_archive_without_dossiers(self):
        with self.assertRaises(ValueError):
            collect.parse_assemblee(archive([]))

    def test_senat_accepts_quoted_latin9_and_filters_old_dossiers(self):
        raw = (
            'Titre;Type de dossier;Date initiale;URL du dossier;État du dossier\r\n'
            '"Les collèges ; leur rénovation";"proposition de loi";"18/07/2024";'
            '"http://www.senat.fr/dossier-legislatif/ppl23-700.html";""\r\n'
            '"Dotations";"projet de loi";"17/07/2024";'
            '"http://www.senat.fr/dossier-legislatif/pjl23-699.html";""\r\n'
        )
        for encoding in ("iso-8859-15", "utf-8-sig"):
            with self.subTest(encoding=encoding):
                row, = collect.parse_senat(raw.encode(encoding))
                self.assertEqual(row["title"], "Les collèges ; leur rénovation")
                self.assertEqual(row["date"], "2024-07-18")
                self.assertEqual(row["url"], "https://www.senat.fr/dossier-legislatif/ppl23-700.html")

    def test_senat_rejects_incompatible_header(self):
        with self.assertRaises(ValueError):
            collect.parse_senat(b"Titre,Date,URL\na,b,c")

    def test_partial_failure_keeps_previous_items_and_rss_updates_are_idempotent(self):
        rss = (
            '<?xml version="1.0" encoding="iso-8859-15"?>'
            '<rss><channel><item><title>Finances des départements</title>'
            '<link>http://www.senat.fr/leg/ppl25-7.html</link>'
            '<pubDate>Sat,28 Nov 2026 02:03:37 GMT</pubDate>'
            '</item></channel></rss>'
        ).encode("iso-8859-15")
        previous_row = {
            "title": "Budget", "date": "2025-10-14", "source": collect.ASSEMBLEE,
            "url": "https://www.assemblee-nationale.fr/dyn/17/dossiers/budget",
            "category": "budget", "themes": [],
        }
        previous = {"updated": "2025-10-14", "items": [previous_row]}

        def fetch(url):
            if url == collect.RSS_URL:
                return rss
            raise OSError("indisponible")

        result, success = collect.collect(previous, fetch)
        self.assertTrue(success)
        self.assertEqual(len(result["errors"]), 2)
        self.assertEqual(result["items"][0]["title"], "Finances des départements")
        self.assertEqual(result["items"][0]["date"], "2026-11-28")
        self.assertEqual(result["items"][1], previous_row)
        again, _ = collect.collect(result, fetch)
        self.assertEqual(again["items"], result["items"])

    def test_total_failure_preserves_previous_timestamp(self):
        previous = {"updated": "2025-10-14", "items": []}
        result, success = collect.collect(previous, lambda _: b"<html/>")
        self.assertFalse(success)
        self.assertEqual(result["updated"], previous["updated"])
        self.assertEqual(result["items"], previous["items"])
        self.assertEqual(len(result["errors"]), 3)


if __name__ == "__main__":
    unittest.main()
