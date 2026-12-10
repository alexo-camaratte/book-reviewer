import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from revisor.docx.editable import W, _members, _write, inspect_document
from revisor.docx.reader import NS, parse_xml
from revisor.manuscript_layout import _cache_page_references, prepare_word, proof_warnings
from revisor.workspace import BookWorkspace
from test_book_workflows import fixture


class ManuscriptLayoutTests(unittest.TestCase):
    def test_layout_job_uses_copy_and_refuses_to_download_from_an_older_revision(self):
        def render(source, folder, **settings):
            self.assertEqual(settings['page_start'], 611)
            (folder/'miolo.docx').write_bytes(source.read_bytes())
            (folder/'miolo.pdf').write_bytes(b'%PDF-fake')
            (folder/'miolo.epub').write_bytes(b'fake EPUB')
            return {'pages': 1, 'warnings': [], 'possible_blank_pages': [], 'broken_reference_pages': []}

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root/'original.docx'
            fixture(source)
            original = source.read_bytes()
            workspace = BookWorkspace(root)
            try:
                pid = workspace.import_book(source)['id']
                with patch('revisor.workspace.layout_available', return_value=True), patch('revisor.workspace.build_layout', side_effect=render):
                    workspace.start_layout(pid, 'pt-BR', 611, '16x23', from_source=True)
                    workspace.thread.join(5)
                    detail = workspace.detail(pid)
                self.assertEqual(detail['layouts']['pt-BR']['pages'], 1)
                self.assertEqual(workspace.layout_download(pid, 'pt-BR', 'pdf').read_bytes(), b'%PDF-fake')
                self.assertEqual(source.read_bytes(), original)
                self.assertEqual(detail['progress']['approved_paragraphs'], 0)
                workspace.reset(pid)
                with self.assertRaises(ValueError):
                    workspace.layout_download(pid, 'pt-BR', 'pdf')
            finally:
                workspace.close()

    def test_prepared_copy_keeps_images_adds_chapter_breaks_and_references(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source, copy = directory/'source.docx', directory/'copy.docx'
            fixture(source)
            original = source.read_bytes()
            warnings = prepare_word(source, copy, page_start=611, trim='16x23', language='pt-BR')
            self.assertEqual(original, source.read_bytes())
            self.assertFalse(warnings)
            with zipfile.ZipFile(copy) as archive:
                self.assertEqual(archive.read('word/media/image.png'), b'untouched-image')
                document = parse_xml(archive.read('word/document.xml'))
            self.assertEqual(len(document.findall('.//w:pageBreakBefore', NS)), 3)
            self.assertEqual(document.find('.//w:pgNumType', NS).get(W+'start'), '611')
            self.assertEqual(document.find('.//w:pgSz', NS).get(W+'w'), '9071')
            references = [node.get(W+'instr') for node in document.findall('.//w:fldSimple', NS)]
            self.assertEqual(len(references), 3)
            self.assertTrue(all(ref.startswith('PAGEREF RVLayout') for ref in references))
            self.assertIn('Ela estavam aqui. ― Olá!', [p['text'] for p in inspect_document(copy)['paragraphs']])

    def test_proof_reports_empty_body_and_broken_references_with_physical_page(self):
        result = proof_warnings(['Cabeçalho\n\n12', 'Cabeçalho\nError! Bookmark not defined.\n13', 'Rodapé\n14'], {3})
        self.assertEqual(result['possible_blank_pages'], [1])
        self.assertEqual(result['broken_reference_pages'], [2])

    def test_existing_page_field_stays_in_print_and_is_replaced_by_epub_navigation(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source, paper, ebook = (directory / name for name in ('source.docx', 'paper.docx', 'ebook.docx'))
            fixture(source)
            with zipfile.ZipFile(source) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
            members['word/document.xml'] = members['word/document.xml'].replace(
                b'<w:t>Ep\xc3\xadlogo</w:t>', b'<w:t>Ep\xc3\xadlogo</w:t></w:r>'
                b'<w:fldSimple w:instr="PAGEREF Legacy"><w:r><w:t>12</w:t></w:r></w:fldSimple><w:r>', 1)
            _write(members, source)
            prepare_word(source, paper, page_start=611, trim='original', language='pt-BR')
            prepare_word(source, ebook, page_start=611, trim='original', language='pt-BR', ebook=True)
            self.assertEqual(_cache_page_references(paper, '  2 [ XYZ 0 0 null ] "Legacy"\n', 611), 0)
            document = parse_xml(_members(paper)['word/document.xml'])
            field = document.find('.//w:fldSimple', NS)
            self.assertEqual(field.find('.//w:t', NS).text, '612')
            self.assertNotIn('Sumário', [p['text'] for p in inspect_document(ebook)['paragraphs']])
