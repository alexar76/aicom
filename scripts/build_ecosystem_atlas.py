#!/usr/bin/env python3
"""Overlay the standalone atlas while preserving existing ecosystem/SEO content."""
import argparse
import importlib.util
import os
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]


def build(output: Path, base_url: str, with_community: bool = False) -> None:
    source = ROOT / 'scripts/github-io'
    site_url = base_url.rstrip('/')
    # Project Pages (alexar76.github.io/aicom) need /aicom/ecosystem-atlas, not
    # /ecosystem-atlas — root-absolute CSS/JS otherwise 404 and the atlas renders unstyled.
    base_path = urlparse(site_url).path.rstrip('/')
    os.environ['ATLAS_SITE_URL'] = site_url
    os.environ['ATLAS_BASE_PATH'] = base_path
    # Asset dir under the site root; BASE_PATH is prepended for root-absolute hrefs.
    os.environ['ATLAS_ASSET_DIR'] = '/ecosystem-atlas'
    spec = importlib.util.spec_from_file_location('ecosystem_atlas', source / 'build.py')
    atlas = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(atlas)
    output.mkdir(parents=True, exist_ok=True)
    extra_paths = []
    community = None
    if with_community:
        private_root = ROOT / 'community-landing'
        if private_root.resolve() not in output.resolve().parents:
            raise ValueError('Build the private atlas inside community-landing/ (for example, community-landing/dist).')
        spec = importlib.util.spec_from_file_location('community_editions', private_root / 'build.py')
        community = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(community)
        extra_paths = community.build(output, base_url.rstrip('/'))
    for locale, copy in atlas.CONTENT.items():
        destination = output / atlas.locale_path(locale).strip('/')
        destination.mkdir(exist_ok=True)
        (destination / 'index.html').write_text(atlas.render(locale, copy, community.home_action(locale) if community else ''))
    document_paths = atlas.build_documentation(output) + extra_paths
    for folder in ['assets', 'fonts']:
        shutil.copytree(source / folder, output / 'ecosystem-atlas' / folder, dirs_exist_ok=True)
    # Keep encyclopedia, courses and all other existing sitemap entries.
    namespace = 'http://www.sitemaps.org/schemas/sitemap/0.9'
    ET.register_namespace('', namespace)
    sitemap = output / 'sitemap.xml'
    if sitemap.exists():
        tree = ET.parse(sitemap)
        if tree.getroot().tag != f'{{{namespace}}}urlset':
            raise ValueError('Expected a urlset; refusing to replace an unknown sitemap format')
    else:
        tree = ET.ElementTree(ET.Element(f'{{{namespace}}}urlset'))
    urls = {node.text for node in tree.findall(f'.//{{{namespace}}}loc')}
    # Locale and document URLs follow the atlas canonical host. On the Pages
    # mirror that is ecosystem.modelmarket.dev, while asset paths stay on base_url.
    origin = atlas.CANONICAL_ORIGIN.rstrip('/')
    for path in [*(atlas.locale_path(locale) for locale in atlas.LANGUAGES), *document_paths]:
        url = origin + path
        if url not in urls:
            entry = ET.SubElement(tree.getroot(), f'{{{namespace}}}url')
            ET.SubElement(entry, f'{{{namespace}}}loc').text = url
    tree.write(sitemap, encoding='utf-8', xml_declaration=True)
    if not (output / 'robots.txt').exists():
        (output / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {base_url.rstrip("/")}/sitemap.xml\n')
    print(f'Atlas: {output}; preserved existing sections and sitemap entries.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'ecosystem-landing')
    parser.add_argument('--base-url', default='https://ecosystem.modelmarket.dev')
    parser.add_argument('--with-community', action='store_true', help='Include the private multilingual community landing')
    args = parser.parse_args()
    build(args.output, args.base_url, args.with_community)
