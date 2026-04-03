#!/usr/bin/env python3
"""Génère un journal hebdomadaire au format PDF avec une mise en page professionnelle."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
import textwrap

PAGE_WIDTH = 595  # A4 portrait
PAGE_HEIGHT = 842
MARGIN = 45
COLUMN_GAP = 18


@dataclass
class PDFObject:
    number: int
    content: bytes


class SimplePDF:
    def __init__(self) -> None:
        self.objects: list[PDFObject] = []

    def add_object(self, content: bytes) -> int:
        number = len(self.objects) + 1
        self.objects.append(PDFObject(number, content))
        return number

    @staticmethod
    def _escape(text: str) -> str:
        return text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')

    def build(self, output_path: Path, page_streams: list[str]) -> None:
        font_obj = self.add_object(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
        bold_obj = self.add_object(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

        page_ids: list[int] = []
        stream_ids: list[int] = []

        for stream in page_streams:
            encoded = stream.encode('latin-1', errors='replace')
            stream_obj = self.add_object(
                b"<< /Length " + str(len(encoded)).encode() + b" >>\nstream\n" + encoded + b"\nendstream"
            )
            stream_ids.append(stream_obj)

        pages_obj_placeholder = self.add_object(b"")

        for stream_obj in stream_ids:
            page_content = (
                f"<< /Type /Page /Parent {pages_obj_placeholder} 0 R "
                f"/MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
                f"/Resources << /Font << /F1 {font_obj} 0 R /F2 {bold_obj} 0 R >> >> "
                f"/Contents {stream_obj} 0 R >>"
            ).encode()
            page_ids.append(self.add_object(page_content))

        kids = " ".join(f"{pid} 0 R" for pid in page_ids)
        pages_content = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode()
        self.objects[pages_obj_placeholder - 1] = PDFObject(pages_obj_placeholder, pages_content)

        catalog_obj = self.add_object(f"<< /Type /Catalog /Pages {pages_obj_placeholder} 0 R >>".encode())

        xref_positions: list[int] = [0]
        output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")

        for obj in self.objects:
            xref_positions.append(len(output))
            output.extend(f"{obj.number} 0 obj\n".encode())
            output.extend(obj.content)
            output.extend(b"\nendobj\n")

        xref_start = len(output)
        output.extend(f"xref\n0 {len(self.objects)+1}\n".encode())
        output.extend(b"0000000000 65535 f \n")
        for pos in xref_positions[1:]:
            output.extend(f"{pos:010} 00000 n \n".encode())

        trailer = (
            f"trailer\n<< /Size {len(self.objects)+1} /Root {catalog_obj} 0 R >>\n"
            f"startxref\n{xref_start}\n%%EOF\n"
        )
        output.extend(trailer.encode())
        output_path.write_bytes(output)


def txt(x: float, y: float, text: str, size: int = 11, bold: bool = False) -> str:
    font = "F2" if bold else "F1"
    clean = SimplePDF._escape(text)
    return f"BT /{font} {size} Tf {x:.1f} {y:.1f} Td ({clean}) Tj ET\n"


def multiline(x: float, y: float, text: str, width_chars: int, size: int = 10, leading: int = 13) -> str:
    lines = textwrap.wrap(text, width=width_chars)
    parts = [f"BT /F1 {size} Tf {x:.1f} {y:.1f} Td {leading} TL"]
    for i, line in enumerate(lines):
        line = SimplePDF._escape(line)
        if i == 0:
            parts.append(f"({line}) Tj")
        else:
            parts.append(f"T* ({line}) Tj")
    parts.append("ET\n")
    return "\n".join(parts)


def rect(x: float, y: float, w: float, h: float, fill_gray: float | None = None) -> str:
    if fill_gray is None:
        return f"{x:.1f} {y:.1f} {w:.1f} {h:.1f} re S\n"
    return f"q {fill_gray:.2f} g {x:.1f} {y:.1f} {w:.1f} {h:.1f} re f Q\n"


def cover_page() -> str:
    today = date.today().strftime('%d/%m/%Y')
    content = ""
    content += rect(0, PAGE_HEIGHT - 120, PAGE_WIDTH, 120, fill_gray=0.9)
    content += txt(MARGIN, PAGE_HEIGHT - 62, "LE QUOTIDIEN HEBDO", size=34, bold=True)
    content += txt(MARGIN, PAGE_HEIGHT - 95, f"Edition du {today} | N° 128", size=11)

    content += txt(MARGIN, PAGE_HEIGHT - 170, "UNE | Transition énergétique : les quartiers passent à l'action", size=20, bold=True)
    lead = (
        "Dans plusieurs villes francophones, des habitants, des commerçants et des collectivités"
        " investissent ensemble pour réduire les factures, renforcer la résilience et accélérer"
        " la rénovation des bâtiments."
    )
    content += multiline(MARGIN, PAGE_HEIGHT - 205, lead, width_chars=92, size=12, leading=16)

    content += rect(MARGIN, PAGE_HEIGHT - 500, PAGE_WIDTH - 2 * MARGIN, 250, fill_gray=0.82)
    content += txt(MARGIN + 16, PAGE_HEIGHT - 275, "PHOTO DE UNE", size=28, bold=True)
    content += txt(MARGIN + 16, PAGE_HEIGHT - 305, "Coopérative citoyenne inaugurant des panneaux solaires sur une école.", size=12)

    content += txt(MARGIN, 285, "A lire cette semaine", size=15, bold=True)
    bullets = [
        "• Dossier économie : l'épargne locale finance les commerces de proximité.",
        "• Grand entretien : comment réinventer la mobilité quotidienne.",
        "• Culture : les librairies indépendantes séduisent une nouvelle génération.",
        "• Sport : les clubs amateurs deviennent des moteurs d'inclusion sociale.",
    ]
    y = 260
    for b in bullets:
        content += txt(MARGIN + 8, y, b, size=12)
        y -= 24
    return content


def two_column_page(title: str, subtitle: str, left_text: str, right_text: str, photo_caption: str) -> str:
    content = ""
    content += txt(MARGIN, PAGE_HEIGHT - 50, title, size=23, bold=True)
    content += txt(MARGIN, PAGE_HEIGHT - 75, subtitle, size=12)

    col_width = (PAGE_WIDTH - 2 * MARGIN - COLUMN_GAP) / 2
    left_x = MARGIN
    right_x = MARGIN + col_width + COLUMN_GAP

    content += rect(left_x, PAGE_HEIGHT - 315, col_width, 170, fill_gray=0.87)
    content += txt(left_x + 10, PAGE_HEIGHT - 220, "PHOTO", size=20, bold=True)
    content += multiline(left_x + 10, PAGE_HEIGHT - 240, photo_caption, width_chars=42, size=9, leading=11)

    content += multiline(left_x, PAGE_HEIGHT - 340, left_text, width_chars=53, size=10, leading=13)
    content += multiline(right_x, PAGE_HEIGHT - 145, right_text, width_chars=53, size=10, leading=13)
    return content


def last_page() -> str:
    content = ""
    content += txt(MARGIN, PAGE_HEIGHT - 52, "CULTURE & SOCIETE", size=24, bold=True)
    content += txt(MARGIN, PAGE_HEIGHT - 78, "La lecture publique, nouveau lieu de lien social", size=13)

    main = (
        "Dans de nombreuses communes, les bibliothèques ne se contentent plus de prêter des ouvrages. "
        "Elles deviennent des maisons de quartier ouvertes à tous : aide administrative, ateliers "
        "d'écriture, apprentissage numérique et programmation intergénérationnelle. Cette mutation "
        "répond à une demande concrète : disposer d'espaces calmes, gratuits et accessibles, où l'on "
        "peut apprendre, rencontrer et débattre. "
        "\n\n"
        "Les équipes de terrain constatent aussi une évolution des usages. Les adolescents y viennent "
        "pour préparer des projets collectifs, les travailleurs indépendants pour disposer d'un cadre "
        "de travail stable, les seniors pour maintenir un lien social régulier. En parallèle, les "
        "partenariats avec les écoles et les associations culturelles renforcent la portée locale des "
        "initiatives. L'enjeu n'est pas uniquement culturel : il est démocratique, parce qu'il soutient "
        "l'accès à l'information de qualité et la participation citoyenne."
    )

    content += multiline(MARGIN, PAGE_HEIGHT - 115, main, width_chars=98, size=10, leading=14)
    content += rect(MARGIN, 205, PAGE_WIDTH - 2 * MARGIN, 120, fill_gray=0.9)
    content += txt(MARGIN + 10, 282, "AGENDA DU WEEK-END", size=14, bold=True)
    agenda = [
        "• Samedi 10h : marché des producteurs et débat sur l'alimentation durable.",
        "• Samedi 15h : tournoi interquartiers de football féminin.",
        "• Dimanche 11h : parcours urbain guidé sur le patrimoine industriel.",
        "• Dimanche 17h : concert solidaire pour la rénovation d'une salle associative.",
    ]
    y = 258
    for line in agenda:
        content += txt(MARGIN + 14, y, line, size=10)
        y -= 20
    content += txt(MARGIN, 90, "Rédaction: redaction@lequotidienhebdo.example | Abonnement: +32 000 00 00 00", size=9)
    return content


def build_pages() -> list[str]:
    article1_left = (
        "Le succès des projets énergétiques locaux n'est plus anecdotique. Dans plusieurs régions, "
        "des copropriétés et des écoles ont créé des achats groupés pour isoler les bâtiments, "
        "installer des pompes à chaleur et moderniser l'éclairage public. Les premiers résultats "
        "montrent une baisse tangible des dépenses de fonctionnement. Au-delà du gain financier, les "
        "habitants soulignent un bénéfice moins visible mais essentiel : la capacité à décider ensemble "
        "des priorités et à suivre les investissements sur plusieurs années."
    )
    article1_right = (
        "Les collectivités, de leur côté, adaptent leurs méthodes. Plutôt qu'un grand plan uniforme, "
        "elles privilégient des feuilles de route de quartier avec des objectifs mesurables. Les "
        "financements mêlent subventions, prêts publics et participation citoyenne. Cette gouvernance "
        "partagée limite les retards et améliore l'adhésion des riverains. "
        "\n\n"
        "Les experts rappellent cependant que la formation reste le maillon faible. Sans techniciens "
        "qualifiés en nombre suffisant, les chantiers risquent de s'accumuler. Plusieurs villes lancent "
        "désormais des programmes courts pour accélérer la reconversion professionnelle et répondre aux "
        "besoins du terrain."
    )

    article2_left = (
        "L'économie de proximité retrouve des couleurs grâce à des dispositifs de financement plus "
        "simples. Dans certaines provinces, des fonds d'investissement territoriaux permettent à des "
        "citoyens de soutenir l'ouverture d'une boulangerie, la modernisation d'un atelier ou la reprise "
        "d'un café de quartier. Les montants restent modestes, mais l'effet de levier est important : "
        "chaque euro engagé localement attire souvent des cofinancements bancaires."
    )
    article2_right = (
        "Pour les commerçants, l'intérêt va au-delà du capital. Les structures accompagnent la gestion, "
        "la transition numérique et la communication responsable. Résultat : les projets gagnent en "
        "solidité et résistent mieux aux fluctuations de la demande. "
        "\n\n"
        "Le principal défi reste la visibilité. Beaucoup d'initiatives fonctionnent bien mais peinent à "
        "être connues. Les chambres de commerce souhaitent créer un guichet unique pour simplifier les "
        "démarches et rendre ces outils accessibles à davantage de porteurs de projets."
    )

    return [
        cover_page(),
        two_column_page(
            "POLITIQUE LOCALE",
            "Transition énergétique : un chantier concret, quartier par quartier",
            article1_left,
            article1_right,
            "Inauguration d'un toit solaire sur une école publique après 8 mois de travaux participatifs.",
        ),
        two_column_page(
            "ECONOMIE",
            "Epargne citoyenne: des investissements qui relancent les centres-villes",
            article2_left,
            article2_right,
            "Réouverture d'un commerce coopératif financé par 240 habitants et deux partenaires locaux.",
        ),
        last_page(),
    ]


if __name__ == '__main__':
    output = Path('journal_hebdomadaire.pdf')
    pdf = SimplePDF()
    pdf.build(output, build_pages())
    print(f"PDF généré: {output}")
