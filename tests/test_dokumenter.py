"""Lesing og oppdeling av filer. PDF-ene lages i testen."""
import docx
import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from research import dokumenter, motor


def lag_pdf(fil, sider):
    """Liten PDF med én tekstlinje per side. Tom streng gir en side uten tekst."""
    w = PdfWriter()
    for tekst in sider:
        side = w.add_blank_page(400, 400)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
        side[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): w._add_object(font)})})
        strom = DecodedStreamObject()
        strom.set_data(f"BT /F1 12 Tf 20 200 Td ({tekst}) Tj ET".encode() if tekst else b"")
        side[NameObject("/Contents")] = w._add_object(strom)
    w.write(fil)
    return fil


def test_pdf_leses_med_sidetall(tmp_path):
    fil = lag_pdf(tmp_path / "a.PDF", ["Minimumsavdrag", "", "Selvkost"])
    assert list(dokumenter.les(fil)) == [(1, "Minimumsavdrag"), (3, "Selvkost")]


def test_docx_leses_med_tabeller(tmp_path):
    d = docx.Document()
    d.add_paragraph("Innledning")
    d.add_table(1, 2).rows[0].cells[0].text = "Budsjett"
    d.save(tmp_path / "a.docx")
    (side, tekst), = dokumenter.les(tmp_path / "a.docx")
    assert side is None and "Innledning" in tekst and "Budsjett" in tekst


def test_odelagt_fil_gir_lesefeil(tmp_path):
    for navn in ("a.pdf", "a.docx"):
        (tmp_path / navn).write_bytes(b"ikke et dokument")
        with pytest.raises(dokumenter.Lesefeil):
            list(dokumenter.les(tmp_path / navn))


def test_lange_avsnitt_deles_uten_tap():
    ord_ = [f"ord{i}" for i in range(900)]
    biter = dokumenter.del_opp("Kort start.\n\n" + " ".join(ord_) + "\n\n" + "x" * 2500, 1000)
    assert all(len(b) <= 1000 for b in biter)
    assert " ".join(biter).split()[2:902] == ord_
    assert sum(b.count("x") for b in biter) == 2500


def test_filer_til_rapporten_mister_ikke_tekst(tmp_path):
    (tmp_path / "a.md").write_text("fyll " * 400 + "SISTE", encoding="utf-8")
    lag_pdf(tmp_path / "b.pdf", ["Fra PDF"])
    kilder = motor.les_filer(tmp_path, 1200)
    assert any("SISTE" in x.utdrag for x in kilder)
    assert [x.url for x in kilder if "Fra PDF" in x.utdrag] == ["b.pdf, s. 1"]


def test_en_ulesbar_fil_stopper_ikke_de_andre(tmp_path):
    (tmp_path / "a.pdf").write_bytes(b"x")
    (tmp_path / "b.md").write_text("Tekst", encoding="utf-8")
    assert [x.utdrag for x in motor.les_filer(tmp_path, 1200)] == ["Tekst"]
