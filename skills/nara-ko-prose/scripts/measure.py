#!/usr/bin/env python3
"""Count what a ko-prose rewrite changed, so the result reports numbers instead of an estimate.

usage: measure.py <before.txt> <after.txt>
       measure.py -      (stdin: the original, a line holding only "=====", the rewrite)
"""

import difflib
import re
import statistics
import sys
import unicodedata

SEPARATOR = "====="
SENTENCE_END = re.compile(
    r"(?<=[.!?。？！…])\s+|(?<=[.!?。？！…][\"'”’)\]])\s+|(?<=[。？！])(?=\S)|\n+"
)
EDGE_PUNCT = re.compile(r"^[^\w가-힣]+|[^\w가-힣]+$")
# Every character is lined up except spacing and the punctuation at the edge of a word, so a
# spacing or comma fix counts as no change while a changed symbol (▲/▼, !=, 3.5/35) does.
OPENING = "\"'“‘(["
CLOSING = ".,!?;:…。，、？！\"'”’)]"
# Stands between two words that meet digit to digit, so "2, 3일" and "23일" do not read the same.
DIGIT_GAP = "\u2423"
# Single letters (다, 이, 는) line up between unrelated sentences by chance.
MIN_RUN = 2
# Text that changed place is looked for only in longer runs: endings like "수 있습니다" repeat everywhere.
MOVED_RUN = 5
# A sentence is kept when more than this share of its words (two letters or more) starts on a lined-up stem.
KEPT_SHARE = 0.5


def sentences(text):
    return [s.strip() for s in SENTENCE_END.split(text) if s.strip()]


def words(sentence):
    return [w for w in (EDGE_PUNCT.sub("", t) for t in sentence.split()) if w]


class Side:
    """One text as a letter sequence that remembers the word and the sentence of every letter."""

    def __init__(self, text, name):
        self.name = name
        self.sentences = sentences(text)
        self.letters, self.word_at = [], []
        self.words = []  # (sentence index, first letter position, letter count)
        self.spans = []  # (first letter position, end) of each sentence
        for index, sentence in enumerate(self.sentences):
            start = len(self.letters)
            tokens = sentence.split()
            for n, token in enumerate(tokens):
                found = list(token.lstrip(OPENING).rstrip(CLOSING))
                following = tokens[n + 1].lstrip(OPENING)[:1] if n + 1 < len(tokens) else ""
                if found and found[-1].isdigit() and following.isdigit():
                    found.append(DIGIT_GAP)
                if found:
                    self.word_at += [len(self.words)] * len(found)
                    self.words.append((index, len(self.letters), len(found)))
                    self.letters += found
            self.spans.append((start, len(self.letters)))
            # Equal to nothing on the other side, so no run crosses a sentence boundary and
            # borrows the ending of a neighbouring sentence.
            self.letters.append((name, index))
            self.word_at.append(None)
        self.partner = [None] * len(self.letters)

    def sentence_at(self, at):
        return self.words[self.word_at[at]][0]

    def is_one_letter_word(self, at):
        return self.words[self.word_at[at]][2] == 1

    def is_whole_sentence(self, at, size):
        return self.spans[self.sentence_at(at)] == (at, at + size)

    def unpair(self, other, sentence):
        for at in range(*self.spans[sentence]):
            if self.partner[at] is not None:
                other.partner[self.partner[at]] = None
                self.partner[at] = None

    def moved_ends(self, other, dropped):
        """Kept sentences whose last letter is paired with a letter that does not end a sentence."""
        count = 0
        for index, (start, end) in enumerate(self.spans):
            if index in dropped or start == end or self.partner[end - 1] is None:
                continue
            count += other.word_at[self.partner[end - 1] + 1] is not None
        return count

    def unmatched(self):
        """The letters without a partner and the position of each. A matched stretch leaves a
        break behind, so the letters on its two sides never read as one run."""
        letters, positions = [], []
        for at, letter in enumerate(self.letters):
            if self.partner[at] is None:
                letters.append(letter)
                positions.append(at)
            elif positions and positions[-1] is not None:
                letters.append((self.name, "break", at))
                positions.append(None)
        return letters, positions

    def share(self, sentence):
        """Share of the sentence's words whose first two letters lined up together."""
        stems = [
            self.partner[start] is not None and self.partner[start + 1] == self.partner[start] + 1
            for index, start, count in self.words
            if index == sentence and count > 1
        ]
        if stems:
            return sum(stems) / len(stems)
        start, end = self.spans[sentence]
        paired = sum(1 for at in range(start, end) if self.partner[at] is not None)
        return paired / (end - start) if end > start else 1.0

    def dropped(self):
        return {i for i in range(len(self.sentences)) if self.share(i) <= KEPT_SHARE}

    def differing(self, start, end, dropped, seen):
        """Count the not-yet-seen words of kept sentences that hold an unpaired letter in [start, end)."""
        found = set()
        for at in range(start, end):
            word = self.word_at[at]
            if word is None or self.partner[at] is not None or word in seen:
                continue
            if self.words[word][0] not in dropped:
                found.add(word)
        seen |= found
        return len(found)


def line_up(before, after, accept):
    """Pair, in order, the letters neither side has paired yet. Returns the pairs it made."""
    a, a_at = before.unmatched()
    b, b_at = after.unmatched()
    pairs = []
    for block in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        if not block.size or not accept(a_at[block.a], b_at[block.b], block.size):
            continue
        for k in range(block.size):
            i, j = a_at[block.a + k], b_at[block.b + k]
            before.partner[i], after.partner[j] = j, i
            pairs.append((i, j))
    return pairs


def changed_words(before, after, chain, lost, fresh):
    """Words that differ, counted gap by gap between the letters paired in order: inside one gap a
    replaced word shows on both sides, an inserted or removed word on one side only."""
    changed, seen_before, seen_after = 0, set(), set()
    last_i, last_j = -1, -1
    for i, j in chain + [(len(before.letters), len(after.letters))]:
        changed += max(
            before.differing(last_i + 1, i, lost, seen_before),
            after.differing(last_j + 1, j, fresh, seen_after),
        )
        last_i, last_j = i, j
    return changed


def profile(sents):
    lengths = [len(words(s)) for s in sents]
    return {
        "comma": sum(1 for s in sents if "," in s) / len(sents),
        "mean": statistics.fmean(lengths),
        "sd": statistics.pstdev(lengths),
    }


def measure(before_text, after_text):
    before, after = (
        Side(unicodedata.normalize("NFC", text.replace("\ufeff", "")), name)
        for text, name in ((before_text, "before"), (after_text, "after"))
    )
    if not before.sentences or not after.sentences:
        raise ValueError("원문과 고친 글이 모두 있어야 한다")
    chain = line_up(
        before,
        after,
        lambda i, j, size: size >= MIN_RUN or (before.is_one_letter_word(i) and after.is_one_letter_word(j)),
    )
    # A sentence the first pass could not place keeps only chance pairs (니다, 으로); they would
    # stop the next passes from finding it whole somewhere else.
    for index in before.dropped():
        before.unpair(after, index)
    for index in after.dropped():
        after.unpair(before, index)
    chain = [(i, j) for i, j in chain if before.partner[i] == j]
    # The first pass pairs in order only, so text that changed place is still unpaired on both sides.
    moved_at = set()
    while True:
        pairs = line_up(
            before,
            after,
            lambda i, j, size: size >= MOVED_RUN
            or (before.is_whole_sentence(i, size) and after.is_whole_sentence(j, size)),
        )
        if not pairs:
            break
        moved_at |= {j for _, j in pairs}
    lost, fresh = before.dropped(), after.dropped()
    total = sum(1 for index, _, _ in before.words if index not in lost)
    changed = changed_words(before, after, chain, lost, fresh)
    moved = {after.sentence_at(j) for j in moved_at} - fresh
    return {
        "deleted": [before.sentences[i] for i in sorted(lost)],
        "added": [after.sentences[j] for j in sorted(fresh)],
        "moved": [after.sentences[j] for j in sorted(moved)],
        "changed": changed,
        "total": total,
        "boundaries": before.moved_ends(after, lost) + after.moved_ends(before, fresh),
        "rate": changed / total if total else (None if lost or fresh else 0.0),
        "before": profile(before.sentences),
        "after": profile(after.sentences),
    }


def report(result):
    lines = [f"지운 문장 {len(result['deleted'])}개"]
    lines += [f"  - {s}" for s in result["deleted"]]
    lines.append(f"새 문장 {len(result['added'])}개")
    lines += [f"  - {s}" for s in result["added"]]
    if result["moved"]:
        lines.append(f"순서가 바뀐 문장 {len(result['moved'])}개")
        lines += [f"  - {s}" for s in result["moved"]]
    if result["boundaries"]:
        lines.append(f"문장 경계가 바뀐 곳 {result['boundaries']}곳")
    if result["rate"] is None:
        lines.append("남은 문장 없음: 원문의 모든 문장이 지워졌거나 새 문장으로 바뀌었다")
    else:
        lines.append(f"남은 문장 변경률 {result['rate']:.0%} (어절 {result['changed']}/{result['total']})")
    b, a = result["before"], result["after"]
    lines.append(f"쉼표 든 문장 {b['comma']:.0%} → {a['comma']:.0%}")
    lines.append(
        f"문장 길이 표준편차 {b['sd']:.1f} → {a['sd']:.1f} 어절 (평균 {b['mean']:.1f} → {a['mean']:.1f})"
    )
    return "\n".join(lines)


def read_inputs(argv):
    if argv == ["-"]:
        if sys.stdin is None:
            raise ValueError("표준 입력이 닫혀 있다")
        lines = sys.stdin.read().replace("\r\n", "\n").split("\n")
        marks = [n for n, line in enumerate(lines) if line.strip() == SEPARATOR]
        if len(marks) != 1:
            raise ValueError(
                f'표준 입력에 "{SEPARATOR}"만 있는 줄이 하나 있어야 한다 (지금 {len(marks)}개). '
                "글 안에 그 줄이 있으면 파일 두 개로 넘긴다"
            )
        return "\n".join(lines[: marks[0]]), "\n".join(lines[marks[0] + 1 :])
    if len(argv) == 2:
        return tuple(open(path, encoding="utf-8").read() for path in argv)
    raise ValueError(__doc__.strip())


def main(argv):
    try:
        print(report(measure(*read_inputs(argv))))
    except (ValueError, OSError) as error:
        print(f"측정 실패: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
