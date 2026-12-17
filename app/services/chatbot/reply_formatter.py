import re
import textwrap


class ReplyFormatter:
    def __init__(
        self,
        max_lines: int = 5,
        max_line_length: int = 44,
        follow_up_line: str = "Pregúntame por otro tema si quieres.",
    ) -> None:
        self.max_lines = max_lines
        self.max_line_length = max_line_length
        self.follow_up_line = follow_up_line

    def format(self, content: str) -> str:
        normalized = " ".join(content.split())
        lines = self._wrap(normalized)
        if len(lines) <= self.max_lines:
            return "\n".join(lines)

        answer_lines = self._truncate_sentences(normalized)
        if not answer_lines:
            answer_lines = self._truncate_words(normalized)
        answer_lines.append(self.follow_up_line)
        return "\n".join(answer_lines)

    def _wrap(self, text: str) -> list[str]:
        return textwrap.wrap(
            text,
            width=self.max_line_length,
            break_long_words=True,
            break_on_hyphens=False,
        )

    def _truncate_sentences(self, normalized: str) -> list[str]:
        answer_lines: list[str] = []
        limit = self.max_lines - 1
        for sentence in re.split(r"(?<=[.!?])\s+", normalized):
            if not sentence.endswith((".", "!", "?")):
                break
            sentence_lines = self._wrap(sentence)
            if len(answer_lines) + len(sentence_lines) > limit:
                break
            answer_lines.extend(sentence_lines)
        return answer_lines

    def _truncate_words(self, normalized: str) -> list[str]:
        lines = self._wrap(normalized)[: self.max_lines - 1]
        if not lines:
            return []
        last_line = lines[-1][: self.max_line_length - 1].rstrip()
        if " " in last_line:
            last_line = last_line.rsplit(" ", 1)[0]
        lines[-1] = f"{last_line}."
        return lines
