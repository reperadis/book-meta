"""Совместимый реэкспорт разбора номера формулы из LaTeX (реализация в rules.latex)."""
from book_meta.rules.latex import extract_tag_from_latex

__all__ = ["extract_tag_from_latex"]
