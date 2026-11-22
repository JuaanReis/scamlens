import re
import unicodedata
from os import replace
from pathlib import Path
from threading import RLock

BLOCKED_WORDS_FILE = Path(__file__).with_name("blocked_words.txt")
_FILE_HEADER = (
    "# Adicione uma palavra ou expressão por linha.\n"
    "# O filtro ignora maiúsculas/minúsculas e acentos; linhas iniciadas por # são comentários.\n"
)

def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).casefold()
    value = "".join(char for char in value if not unicodedata.combining(char))
    return " ".join(value.split())

def _clean_term(value: str) -> tuple[str, str]:
    if not isinstance(value, str):
        raise ValueError("A palavra bloqueada precisa ser um texto")

    display_term = value.strip()
    if not display_term or not _normalize(display_term):
        raise ValueError("A palavra bloqueada não pode ficar vazia")
    if "\n" in display_term or "\r" in display_term:
        raise ValueError("Informe apenas uma palavra ou expressão por vez")
    if display_term.startswith("#"):
        raise ValueError("A palavra bloqueada não pode começar com #")

    return display_term, _normalize(display_term)

def _compile_term(normalized_term: str) -> re.Pattern[str]:
    expression = (
        r"(?<!\w)"
        + r"\s+".join(re.escape(part) for part in normalized_term.split())
        + r"(?!\w)"
    )
    return re.compile(expression)

class BlockedWordList:
    """In-memory blocklist persisted to a text file on updates."""

    def __init__(self, file_path: Path):
        self.file_path = Path(file_path)
        self._lock = RLock()
        self._terms = self._read_file()
        self._patterns = self._compile_terms(self._terms)

    def _read_file(self) -> dict[str, str]:
        terms: dict[str, str] = {}
        for line in self.file_path.read_text(encoding="utf-8").splitlines():
            display_term = line.strip()
            if not display_term or display_term.startswith("#"):
                continue
            try:
                display_term, normalized_term = _clean_term(display_term)
            except ValueError:
                continue
            terms.setdefault(normalized_term, display_term)
        return terms

    @staticmethod
    def _compile_terms(terms: dict[str, str]) -> tuple[re.Pattern[str], ...]:
        return tuple(_compile_term(term) for term in sorted(terms))

    def _write_file(self, terms: dict[str, str]) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.file_path.with_name(f"{self.file_path.name}.tmp")
        ordered_terms = [terms[key] for key in sorted(terms)]
        content = _FILE_HEADER + "\n".join(ordered_terms) + "\n"
        try:
            temp_path.write_text(content, encoding="utf-8")
            replace(temp_path, self.file_path)
        finally:
            if temp_path.exists():
                temp_path.unlink()

    def list_terms(self) -> list[str]:
        with self._lock:
            return [self._terms[key] for key in sorted(self._terms)]

    def contains(self, content: str) -> bool:
        normalized_content = _normalize(content)
        with self._lock:
            patterns = self._patterns
        return any(pattern.search(normalized_content) for pattern in patterns)

    def add(self, value: str) -> bool:
        display_term, normalized_term = _clean_term(value)
        with self._lock:
            if normalized_term in self._terms:
                return False

            updated_terms = {**self._terms, normalized_term: display_term}
            self._write_file(updated_terms)
            self._terms = updated_terms
            self._patterns = self._compile_terms(updated_terms)
        return True

    def remove(self, value: str) -> bool:
        _, normalized_term = _clean_term(value)
        with self._lock:
            if normalized_term not in self._terms:
                return False

            updated_terms = dict(self._terms)
            del updated_terms[normalized_term]
            self._write_file(updated_terms)
            self._terms = updated_terms
            self._patterns = self._compile_terms(updated_terms)
        return True

blocked_words = BlockedWordList(BLOCKED_WORDS_FILE)

def list_blocked_terms() -> list[str]:
    return blocked_words.list_terms()

def add_blocked_term(value: str) -> bool:
    return blocked_words.add(value)

def remove_blocked_term(value: str) -> bool:
    return blocked_words.remove(value)

def contains_blocked_term(content: str) -> bool:
    return blocked_words.contains(content)
