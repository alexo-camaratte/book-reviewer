"""Prepare a publication copy without modifying the approved DOCX."""
from collections import Counter
import hashlib
import os
from pathlib import Path
import posixpath
import re
import shutil
import subprocess  # nosec B404
from xml.etree import ElementTree as ET  # nosec B405
from zipfile import ZipFile

from revisor.docx.editable import CT_NS, R, REL_NS, W, _members, _paragraph_text, _serialize, _write, inspect_document, normalized
from revisor.docx.reader import NS, parse_xml


LAYOUT_FORMATS = {
    'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'pdf': 'application/pdf',
    'epub': 'application/epub+zip',
}
BREAKING_FIELDS = re.compile(
    r'(?:erro!|error!|¡error!)\s*(?:bookmark|reference|indicador|marcador|fuente|fonte|refer[eê]ncia)',
    re.IGNORECASE,
)
TOC_STYLE = re.compile(r'^(?:toc|sum[aá]rio|indice|[íi]ndice)\s*\d+$', re.IGNORECASE)
SECTION_ORDER = ('headerReference', 'footerReference', 'footnotePr', 'endnotePr', 'type',
                 'pgSz', 'pgMar', 'paperSrc', 'pgBorders', 'lnNumType', 'pgNumType', 'cols')


def _insert_section_property(section, name, attributes):
    element = section.find(W + name)
    if element is None:
        element = ET.Element(W + name)
        following = {W + tag for tag in SECTION_ORDER[SECTION_ORDER.index(name) + 1:]}
        position = next((i for i, child in enumerate(section) if child.tag in following), len(section))
        section.insert(position, element)
    for key, value in attributes.items():
        element.set(W + key, value)
    return element


def _toc_entry(title, bookmark):
    paragraph = ET.Element(W+'p')
    properties = ET.SubElement(paragraph, W+'pPr')
    ET.SubElement(properties, W+'pStyle', {W+'val': 'TOC1'})
    run = ET.SubElement(paragraph, W+'r')
    ET.SubElement(run, W+'t').text = title
    ET.SubElement(run, W+'tab')
    field = ET.SubElement(paragraph, W+'fldSimple', {W+'instr': f'PAGEREF {bookmark} \\h'})
    ET.SubElement(ET.SubElement(field, W+'r'), W+'t').text = '–'
    return paragraph


def _toc_positions(body):
    children = list(body)

    def page_reference(paragraph):
        fields = (node.get(W+'instr', '') for node in paragraph.iter(W+'fldSimple'))
        return any(field.strip().startswith('PAGEREF ') for field in fields) or any(
            (node.text or '').strip().startswith('PAGEREF ') for node in paragraph.iter(W+'instrText'))

    for index, paragraph in enumerate(children):
        if paragraph.tag != W+'p' or normalized(_paragraph_text(paragraph)) not in {'sumario', 'indice', 'indice general', 'sumario geral'}:
            continue
        # Recognize only the contiguous styled TOC or its Word content control.
        end = index + 1
        while end < len(children):
            following = children[end]
            style = following.find('w:pPr/w:pStyle', NS)
            gallery = following.find('w:sdtPr/w:docPartObj/w:docPartGallery', NS)
            if page_reference(following) or (style is not None and TOC_STYLE.fullmatch(style.get(W+'val', ''))) or (
                    gallery is not None and 'table of contents' in gallery.get(W+'val', '').casefold()):
                end += 1
            elif (end > index+1 and end+1 < len(children) and following.tag == W+'p'
                  and len(_paragraph_text(following).strip()) <= 80 and page_reference(children[end+1])):
                end += 2  # Some hand-built indexes put the label on its own line.
            else:
                break
        return index, end, any(page_reference(item) for item in children[index+1:end])
    return None


def _artwork_warnings(members, body):
    xml = members.get('word/_rels/document.xml.rels')
    if not xml:
        return []
    related = {element.get('Id'): element.get('Target', '') for element in parse_xml(xml)
               if element.get('Type', '').endswith('/image') and element.get('TargetMode') != 'External'}
    names = {key: name.lstrip('/') if name.startswith('/') else posixpath.normpath(posixpath.join('word', name))
             for key, name in related.items()}
    digests = {name: hashlib.sha256(members[name]).digest() for name in set(names.values()) if name in members}
    uses = []
    for node in body.iter():
        reference = node.get(R+'embed') or node.get(R+'id')
        if (digest := digests.get(names.get(reference))) is not None:
            uses.append(digest)
    repeated = sum(count > 1 for count in Counter(uses).values())
    return ([f'{repeated} imagem(ns) se repetem no corpo do Word. Confira se há logomarcas ou capas internas a retirar.']
            if repeated else [])


def _add_page_footer(members, section):
    if section.find(W+'footerReference') is not None:
        return
    name = 'word/footerRevisorLayout.xml'
    relationships = 'word/_rels/document.xml.rels'
    rels = parse_xml(members[relationships]) if relationships in members else ET.Element(f'{{{REL_NS}}}Relationships')
    types = parse_xml(members['[Content_Types].xml'])
    if types.tag != f'{{{CT_NS}}}Types':
        # An incomplete package can be inspected by the editorial pipeline but cannot gain relationships.
        return
    exists = {child.get('Id') for child in rels}
    number = 1
    while f'rIdRevisorLayout{number}' in exists or name in members:
        number += 1
        name = f'word/footerRevisorLayout{number}.xml'
    relation = f'rIdRevisorLayout{number}'
    ET.SubElement(rels, f'{{{REL_NS}}}Relationship',
                  {'Id': relation, 'Type': R[1:-1]+'/footer', 'Target': name.split('/')[-1]})
    ET.SubElement(types, f'{{{CT_NS}}}Override', {'PartName': '/'+name,
        'ContentType': 'application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml'})
    footer = ET.Element(W+'ftr')
    paragraph = ET.SubElement(footer, W+'p')
    ET.SubElement(ET.SubElement(paragraph, W+'pPr'), W+'jc', {W+'val': 'center'})
    field = ET.SubElement(paragraph, W+'fldSimple', {W+'instr': 'PAGE'})
    ET.SubElement(ET.SubElement(field, W+'r'), W+'t').text = '1'
    reference = ET.Element(W+'footerReference', {W+'type': 'default', R+'id': relation})
    section.insert(sum(child.tag == W+'headerReference' for child in section), reference)
    members[name] = _serialize(footer, f'<w:ftr xmlns:w="{NS["w"]}"/>'.encode())
    members[relationships] = _serialize(rels, members.get(relationships, f'<Relationships xmlns="{REL_NS}"/>'.encode()))
    members['[Content_Types].xml'] = _serialize(types, members['[Content_Types].xml'])


def prepare_word(source, output, *, page_start, trim, language, ebook=False):
    if type(page_start) is not int or not 1 <= page_start <= 99999 or trim not in {'original', '16x23'}:
        raise ValueError('Escolha um formato válido e uma página inicial entre 1 e 99999.')
    if language not in {'pt-BR', 'es'}:
        raise ValueError('Idioma inválido.')
    members = _members(source)
    xml = members['word/document.xml']
    root = parse_xml(xml)
    body = root.find('w:body', NS)
    if body is None:
        raise ValueError('O Word não contém texto para diagramar.')
    document = inspect_document(source)
    positions = _toc_positions(body)
    body_paragraphs = {id(p) for p in body.findall('w:p', NS)}
    paragraphs = list(body.iter(W+'p'))
    sections = [s for s in document['sections'] if s['key'] != 'frontmatter'
                and id(paragraphs[s['start']-1]) in body_paragraphs]
    warnings = [] if ebook else _artwork_warnings(members, body)
    if not sections:
        warnings.append('Nenhum capítulo foi reconhecido. Marque os títulos no Word com o estilo Título 1.')
    if positions:
        first, end, existing_references = positions
        if ebook or (end > first + 1 and sections and not existing_references):
            for item in list(body)[first if ebook else first+1:end]:
                body.remove(item)
        elif end == first + 1 and sections and not ebook:
            warnings.append('O sumário existente não tem entradas identificáveis. Confira o índice no PDF.')

    used = {node.get(W+'name') for node in root.iter(W+'bookmarkStart')}
    existing_ids = [int(node.get(W+'id')) for node in root.iter(W+'bookmarkStart') if node.get(W+'id', '').isdigit()]
    next_id = max(existing_ids, default=0) + 1
    entries = []
    for section in sections:
        paragraph = paragraphs[section['start'] - 1]
        properties = paragraph.find('w:pPr', NS)
        if properties is None:
            properties = ET.Element(W+'pPr')
            paragraph.insert(0, properties)
        if ebook:
            style = properties.find('w:pStyle', NS)
            if style is None:
                style = ET.Element(W+'pStyle')
                properties.insert(0, style)
            style.set(W+'val', 'Heading1')
            text = _paragraph_text(paragraph)
            # A split drop-cap heading is one title in navigation. Preserve its two paragraphs in print.
            if text.strip() != section['title']:
                following = next((p for p in paragraphs[section['start']:] if _paragraph_text(p).strip()), None)
                if following is not None and id(following) in body_paragraphs:
                    body.remove(following)
                    for child in list(paragraph):
                        if child is not properties:
                            paragraph.remove(child)
                    ET.SubElement(ET.SubElement(paragraph, W+'r'), W+'t').text = section['title']
            continue
        page_break = properties.find('w:pageBreakBefore', NS)
        if page_break is None:
            previous = paragraphs[section['start']-2] if section['start'] > 1 else None
            existing_break = previous is not None and (previous.find('w:pPr/w:sectPr', NS) is not None or
                any(n.get(W+'type') == 'page' for n in previous.iter(W+'br')))
            if previous is not None and not existing_break:
                near_start = {W+'pStyle', W+'keepNext', W+'keepLines'}
                index = next((i for i, child in enumerate(properties) if child.tag not in near_start), len(properties))
                properties.insert(index, ET.Element(W+'pageBreakBefore'))
        else:
            page_break.attrib.pop(W+'val', None)
        while f'RVLayout{next_id}' in used:
            next_id += 1
        bookmark = f'RVLayout{next_id}'
        paragraph.insert(1, ET.Element(W+'bookmarkStart', {W+'id': str(next_id), W+'name': bookmark}))
        ET.SubElement(paragraph, W+'bookmarkEnd', {W+'id': str(next_id)})
        entries.append(_toc_entry(section['title'], bookmark))
        next_id += 1

    if entries and (positions is None or (positions[1] > positions[0] + 1 and not positions[2])):
        if positions is None:
            first = list(body).index(paragraphs[sections[0]['start']-1])
            title = ET.Element(W+'p')
            heading = ET.SubElement(title, W+'pPr')
            ET.SubElement(heading, W+'keepNext')
            ET.SubElement(ET.SubElement(title, W+'r'), W+'t').text = 'Índice' if language == 'es' else 'Sumário'
            body.insert(first, title)
        else:
            first = positions[0]
        for index, entry in enumerate(entries, first + 1):
            body.insert(index, entry)
    if not ebook:
        print_sections = list(root.iter(W+'sectPr'))
        if not print_sections:
            print_sections = [ET.SubElement(body, W+'sectPr')]
        if not any(section.find(W+'footerReference') is not None for section in print_sections):
            _add_page_footer(members, print_sections[0])
        for index, section in enumerate(print_sections):
            if trim == '16x23':
                _insert_section_property(section, 'pgSz', {'w': '9071', 'h': '13039'}).attrib.pop(W+'orient', None)
            if index == 0:
                _insert_section_property(section, 'pgNumType', {'start': str(page_start)})
            elif (numbering := section.find(W+'pgNumType')) is not None:
                numbering.attrib.pop(W+'start', None)
    members['word/document.xml'] = _serialize(root, xml)
    _write(members, output)
    return warnings


def proof_warnings(pages, images):
    edges = Counter(line for page in pages if (lines := [line.strip() for line in page.splitlines() if line.strip()])
                    for line in set((lines[0], lines[-1])))
    blanks = []
    broken = []
    for number, page in enumerate(pages, 1):
        if BREAKING_FIELDS.search(page):
            broken.append(number)
        lines = [line.strip() for line in page.splitlines() if line.strip()]
        body = [line for index, line in enumerate(lines) if not (
            index in {0, len(lines) - 1} and (edges[line] > 1 or re.fullmatch(r'\d+', line)))]
        if number not in images and not any(re.search(r'\w', line) for line in body):
            blanks.append(number)
    return {'possible_blank_pages': blanks, 'broken_reference_pages': broken}


def layout_available():
    return bool(shutil.which(os.environ.get('REVIEW_LAYOUT_SANDBOX') or 'bwrap')
                and all(Path('/usr/bin', app).is_file()
                        for app in ('soffice', 'pandoc', 'pdfinfo', 'pdftotext', 'pdfimages')))


def _convert(folder, program, *arguments):
    sandbox = shutil.which(os.environ.get('REVIEW_LAYOUT_SANDBOX') or 'bwrap')
    # Bubblewrap mounts a fresh filesystem here. The host's temporary directory is inaccessible.
    private_tmp_mount = '/tmp'  # nosec B108
    command = [sandbox, '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
               '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
               '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
               '--dev', '/dev', '--proc', '/proc',
               '--tmpfs', private_tmp_mount,
               '--ro-bind-try', '/etc/fonts', '/etc/fonts',
               '--ro-bind-try', '/etc/libreoffice', '/etc/libreoffice',
               '--bind', str(folder), '/work', '--chdir', '/work',
               '--setenv', 'HOME', '/work', '--setenv', 'PATH', '/usr/bin',
               '--setenv', 'LANG', 'C.UTF-8', '/usr/bin/'+program, *arguments]
    try:
        result = subprocess.run(command, check=True, text=True, encoding='utf-8', errors='replace',
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=180)  # nosec B603
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError('Não foi possível gerar a prova. Confira se o Word abre e tente novamente.') from error
    return result.stdout


def _cache_page_references(word, destination_text, page_start):
    locations = {bookmark: int(page) + page_start - 1
                 for page, bookmark in re.findall(r'(?m)^\s*(\d+)\s+.*?"([^"\r\n]+)"\s*$', destination_text)}
    members = _members(word)
    xml = members['word/document.xml']
    root = parse_xml(xml)
    missing = []

    def set_value(instruction, result):
        reference = re.match(r'\s*PAGEREF\s+"?([^"\s\\]+)', instruction, re.IGNORECASE)
        if reference:
            mark = reference[1]
            if not result or mark not in locations:
                missing.append(mark)
            else:
                result[0].text = str(locations[mark])
                for remaining in result[1:]:
                    remaining.text = ''

    for field in root.iter(W+'fldSimple'):
        set_value(field.get(W+'instr', ''), list(field.iter(W+'t')))
    stack = []
    for node in root.iter():
        if node.tag == W+'fldChar':
            field_type = node.get(W+'fldCharType')
            if field_type == 'begin':
                stack.append({'parts': [], 'result': [], 'separated': False})
            elif stack and field_type == 'separate':
                stack[-1]['separated'] = True
            elif stack and field_type == 'end':
                field = stack.pop()
                set_value(''.join(field['parts']), field['result'])
        elif stack and node.tag == W+'instrText':
            stack[-1]['parts'].append(node.text or '')
        elif stack and node.tag == W+'t' and stack[-1]['separated']:
            stack[-1]['result'].append(node)
    members['word/document.xml'] = _serialize(root, xml)
    _write(members, word)
    return len(missing)


def build_layout(source, folder, *, title, author, language, page_start, trim):
    """Render PDF and EPUB in an offline, per-book sandbox. Return proof findings."""
    if not layout_available():
        raise ValueError('Os conversores do miolo ainda não estão disponíveis neste servidor.')
    word = folder/'miolo.docx'
    warnings = prepare_word(source, word, page_start=page_start, trim=trim, language=language)
    pdf_filter = 'pdf:writer_pdf_Export:{"ExportBookmarksToPDFDestination":{"type":"boolean","value":"true"}}'
    pdf = folder/'miolo.pdf'
    _convert(folder, 'soffice', '-env:UserInstallation=file:///work/office', '--headless',
             '--convert-to', pdf_filter, '--outdir', '/work', '/work/miolo.docx')
    if not pdf.is_file() or not pdf.stat().st_size:
        raise ValueError('O Word não produziu uma prova em PDF.')
    if _cache_page_references(word, _convert(folder, 'pdfinfo', '-dests', '/work/miolo.pdf'), page_start):
        warnings.append('Alguns números de referência do Word não puderam ser confirmados. Confira o PDF antes de publicar.')
    text = _convert(folder, 'pdftotext', '-layout', '/work/miolo.pdf', '-')
    page_text = text.split('\f')
    if page_text[-1] == '':
        page_text.pop()
    if not page_text:
        raise ValueError('O conversor não encontrou páginas no PDF.')
    image_rows = _convert(folder, 'pdfimages', '-list', '/work/miolo.pdf')
    image_uses = {}
    for row in image_rows.splitlines():
        columns = row.split()
        if len(columns) >= 12 and columns[0].isdigit() and columns[2] == 'image':
            image_uses.setdefault(tuple(columns[10:12]), set()).add(int(columns[0]))
    images = {page for used in image_uses.values() if len(used) < max(3, len(page_text) * .8) for page in used}
    prepare_word(source, folder/'digital.docx', page_start=page_start, trim=trim, language=language, ebook=True)
    metadata = ['--metadata', f'title={title}', '--metadata', f'lang={"es-419" if language == "es" else "pt-BR"}']
    if author:
        metadata.extend(('--metadata', f'author={author}'))
    _convert(folder, 'pandoc', '--from=docx', '--to=epub3', '--toc', *metadata,
             '--output=/work/miolo.epub', '/work/digital.docx')
    with ZipFile(folder/'miolo.epub') as ebook:
        if ebook.testzip() or not any(name.endswith('/nav.xhtml') for name in ebook.namelist()):
            raise ValueError('O EPUB gerado não contém a navegação esperada.')
    return {'pages': len(page_text), 'warnings': warnings, **proof_warnings(page_text, images)}
