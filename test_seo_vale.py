"""Regressão do gerador, sem publicar: python3 -m unittest -v test_seo_vale."""
import hashlib
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urljoin, parse_qs
from unittest.mock import patch
import os
import postar
import facebook

import gerar_vale as site


class SEO(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.read_title = False
        self.h1 = 0
        self.meta = {}
        self.canonicals = []
        self.styles = []
        self.links = []
        self.affiliate_buttons = []
        self.share_urls = []
        self.ld = []
        self.schema_text = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self.read_title = True
        elif tag == "h1":
            self.h1 += 1
        elif tag == "meta":
            self.meta[a.get("name")] = a.get("content")
        elif tag == "link":
            if a.get("rel") == "canonical":
                self.canonicals.append(a["href"])
            elif a.get("rel") == "stylesheet":
                self.styles.append(a["href"])
        elif tag == "a" and a.get("href"):
            self.links.append((a["href"], a.get("rel") or ""))
            if "go" in (a.get("class") or "").split():
                self.affiliate_buttons.append(a)
        elif tag == "button" and a.get("id") == "compartilhar":
            self.share_urls.append(a["data-url"])
        elif tag == "script" and a.get("type") == "application/ld+json":
            self.schema_text = ""

    def handle_data(self, data):
        if self.read_title:
            self.title += data
        if self.schema_text is not None:
            self.schema_text += data

    def handle_endtag(self, tag):
        if tag == "title":
            self.read_title = False
        elif tag == "script" and self.schema_text is not None:
            self.ld.append(json.loads(self.schema_text))
            self.schema_text = None


class TestSEO(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.old_out = site.OUT
        site.OUT = cls.root = Path(cls.tmp.name) / "vale"
        site.main()
        cls.entries = [(el.findtext("{*}loc"), el.findtext("{*}lastmod"))
                       for el in ET.parse(cls.root / "sitemap.xml").getroot()]
        cls.pages = {}
        for url, _ in cls.entries:
            path = urlsplit(url).path
            cls.pages[url] = SEO((cls.root / path.strip("/") / "index.html").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        site.OUT = cls.old_out
        cls.tmp.cleanup()

    def test_datas_virada(self):
        ps = [{"data": "31/12/2026"}, {"data": "01/01/2027"}, {"data": "invalida"}]
        self.assertEqual(site.ultima_conferencia(ps), "01/01/2027")
        self.assertEqual(site.iso_data(ps[0]), "2026-12-31")
        self.assertEqual(site.iso_data(ps[1]), "2027-01-01")
        self.assertIsNone(site.iso_data(ps[2]))
        self.assertEqual(site.ultima_conferencia([{}]), "")

    def test_sitemap_indexacao_e_metadados(self):
        self.assertEqual(len(self.entries), len(self.pages))
        titles, descs = set(), set()
        for url, lastmod in self.entries:
            with self.subTest(url=url):
                page = self.pages[url]
                self.assertEqual(page.canonicals, [url])
                self.assertNotIn("noindex", page.meta.get("robots") or "")
                self.assertEqual(page.h1, 1)
                self.assertTrue(page.title.strip())
                self.assertTrue(page.meta["description"])
                self.assertNotIn(page.title, titles)
                self.assertNotIn(page.meta["description"], descs)
                titles.add(page.title)
                descs.add(page.meta["description"])
                if lastmod:
                    self.assertEqual(date.fromisoformat(lastmod).isoformat(), lastmod)

    def test_css_imutavel_e_offline(self):
        css = (self.root / site.CSS_ARQUIVO).read_text(encoding="utf-8")
        self.assertEqual(css, site.CSS_COMPLETO)
        self.assertIn(hashlib.sha256(css.encode()).hexdigest()[:12], site.CSS_ARQUIVO)
        for page in self.pages.values():
            self.assertIn("/" + site.CSS_ARQUIVO, page.styles)
        self.assertIn("/" + site.CSS_ARQUIVO, (self.root / "_headers").read_text())
        self.assertIn("/" + site.CSS_ARQUIVO, (self.root / "sw.js").read_text())

    def test_guias_e_links(self):
        for url, page in self.pages.items():
            for href, _ in page.links:
                dest = urlsplit(urljoin(url, href))
                if dest.netloc != urlsplit(site.SITE).netloc or not dest.path.startswith("/guia/"):
                    continue
                self.assertTrue((self.root / dest.path.strip("/") / "index.html").is_file(), (url, href))
        if site.AULAS_NO_AR and len(site.aulas()) >= 4:
            p = self.pages[site.SITE + "/volta-as-aulas/"]
            self.assertTrue(any(h.startswith("/guia/") and h != "/guia/" for h, _ in p.links))
        for cat, (heading, _) in site.ORIENTACOES_GUIA.items():
            url = f"/guia/{site.slug(cat)}/"
            if site.SITE + url in self.pages:
                p = self.root / url.strip("/") / "index.html"
                self.assertIn(heading, p.read_text(encoding="utf-8"))

    def test_oferta_usa_data_real_e_links_de_afiliado(self):
        for p in site.produtos:
            url = f"{site.SITE}/oferta/{p['slug']}/"
            page = self.pages[url]
            article = next(a for a in page.ld if a.get("@type") == "Article")
            self.assertNotIn("datePublished", article)
            self.assertEqual(article.get("dateModified"), site.iso_data(p))
            self.assertTrue(any(href == p["link"] and "sponsored" in rel.split() for href, rel in page.links))

    def test_compra_direta_no_card_e_atribuicao(self):
        home = self.pages[site.SITE + "/"]
        self.assertGreaterEqual(len(home.affiliate_buttons), len(site.produtos))
        links = {p['link'] for p in site.produtos}
        for a in home.affiliate_buttons:
            self.assertIn(a['href'], links)
            self.assertIn('sponsored', a['rel'].split())
            self.assertTrue(a.get('aria-label'))
            self.assertTrue(a.get('data-o'))
            self.assertTrue(a.get('data-l'))
        css = site.CSS_COMPLETO
        self.assertIn('.slip .sl-p .go{box-sizing:border-box;display:flex;', css)
        self.assertTrue(css.index('.slip .go{display:none}') < css.index('.slip .sl-p .go{'))
        self.assertIn("posicao:pos", site.GA_JS)

    def test_compartilhamento_link_do_site_sem_mudar_afiliado(self):
        for p in site.produtos:
            url = f"{site.SITE}/oferta/{p['slug']}/"
            self.assertEqual(len(self.pages[url].share_urls), 1)
            destino = urlsplit(self.pages[url].share_urls[0])
            self.assertEqual(destino.path, urlsplit(url).path)
            self.assertEqual(parse_qs(destino.query)['utm_source'], ['compartilhamento'])

    def test_campanhas_sociais_nao_alteram_link_de_afiliado(self):
        p = site.produtos[0]
        with patch.dict(os.environ, {"SITE_URL": site.SITE + "/"}):
            teclado = json.loads(postar.botoes(p))["inline_keyboard"]
        self.assertEqual(teclado[0][0]['url'], postar.link(p))
        self.assertEqual(urlsplit(teclado[1][0]['url']).path, f"/oferta/{p['slug']}/")
        self.assertEqual(parse_qs(urlsplit(teclado[1][0]['url']).query)['utm_source'], ['telegram'])
        self.assertEqual(parse_qs(urlsplit(facebook.link(p)).query)['utm_source'], ['facebook'])
        self.assertEqual(postar.url_campanha(p['link'], 'facebook'), p['link'])

    def test_kit_escolar_metodologia_e_atualidade(self):
        ps = []
        dia = date(2027, 1, 2)
        titulos = ["Mochila escolar azul", "Lancheira térmica", "Caderno brochura", "Lápis de cor 12 cores", "Tênis infantil"]
        for i, ((_, cat, _), titulo) in enumerate(zip(site.ESCOLAR_TIPOS, titulos)):
            ps.append({"cat":cat, "titulo":titulo, "slug":f"item-{i}", "preco":i+10.29, "loja":"Mercado Livre", "data":"01/01/2027"})
        ps.extend([{**ps[0], "slug":"outra-loja", "preco":1, "loja":"Shopee"}, {**ps[0], "slug":"vencida", "preco":2,"data":"28/12/2026"}, {**ps[0], "slug":"pendente", "preco":3,"conferir":True}])
        itens = site.itens_kit_escolar(ps, dia)
        self.assertEqual(itens[0][1]["slug"], "item-0")
        self.assertEqual(site.total_kit(itens[:4]), 47.16)
        self.assertEqual(site.total_kit(itens), 61.45)
        self.assertIsNone(site.total_kit(site.itens_kit_escolar(ps[:2], dia)[:4]))
        self.assertIn(site.SITE + site.GUIA_ESCOLAR, self.pages)
        html = (self.root / site.GUIA_ESCOLAR.strip('/') / 'index.html').read_text()
        self.assertIn("Como calculamos", html)
        self.assertIn("antes do frete", html if site.total_kit(site.itens_kit_escolar()[:4]) is not None else "antes do frete")
        self.assertIn(site.SITE + site.GUIA_ESCOLAR, (self.root / "llms.txt").read_text())
        self.assertIn((site.GUIA_ESCOLAR, ""), self.pages[site.SITE + "/guia/"].links)

    def test_paginas_noindex_fora_do_sitemap(self):
        self.assertNotIn(site.SITE + "/cookies/", self.pages)
        for p in site.encerrados:
            url = f"/oferta/{p['slug']}/"
            if site.SITE + url not in self.pages:
                html = (self.root / url.strip("/") / "index.html").read_text(encoding="utf-8")
                self.assertIn("noindex", SEO(html).meta.get("robots") or "")


if __name__ == "__main__":
    unittest.main()
