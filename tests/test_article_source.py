"""Catch syntax corruption independently of optional document dependencies."""
import ast
from pathlib import Path


def test_article_generator_is_valid_python():
    root = Path(__file__).resolve().parents[1]
    ast.parse((root / 'scripts/build_article.py').read_text(encoding='utf-8'))


def test_current_findings_are_readme_only():
    root = Path(__file__).resolve().parents[1]
    template = (root / 'docs/article.template.md').read_text(encoding='utf-8')
    start = '<!-- README-only findings -->'
    end = '<!-- End README-only findings -->'
    assert template.count(start) == template.count(end) == 1
    findings = template.split(start)[1].split(end)[0].strip()
    assert findings and findings in (root / 'README.md').read_text(encoding='utf-8')
    assert findings.splitlines()[0] not in (root / 'reports/thermobridge_article.md').read_text(encoding='utf-8')
