import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import measure

BEFORE = (
    "오늘, 도서관은, 새 열람실을 열었습니다. 열람실은 3층에 있으며, 좌석은 40석입니다. "
    "이를 통해 우리는 더욱 풍요로운 독서 문화를 만들어 나갈 것입니다."
)
AFTER = "오늘 도서관은 새 열람실을 열었습니다. 열람실은 3층에 있고 좌석은 40석입니다."


def run_stdin(text):
    with patch("sys.stdin", io.StringIO(text)), redirect_stdout(io.StringIO()) as out, redirect_stderr(
        io.StringIO()
    ) as err:
        code = measure.main(["-"])
    return code, out.getvalue(), err.getvalue()


class MeasureTest(unittest.TestCase):
    def test_deleted_sentence_is_listed_and_left_out_of_the_rate(self):
        result = measure.measure(BEFORE, AFTER)
        self.assertEqual(len(result["deleted"]), 1)
        self.assertIn("독서 문화", result["deleted"][0])
        # Two kept sentences of five words each; only "있으며" -> "있고" differs once commas are ignored.
        self.assertEqual((result["changed"], result["total"]), (1, 10))

    def test_comma_share_before_and_after(self):
        result = measure.measure(BEFORE, AFTER)
        self.assertAlmostEqual(result["before"]["comma"], 2 / 3)
        self.assertEqual(result["after"]["comma"], 0)

    def test_identical_text_changes_nothing(self):
        result = measure.measure(AFTER, AFTER)
        self.assertEqual(
            (result["changed"], result["deleted"], result["added"], result["moved"]), (0, [], [], [])
        )

    def test_sentence_that_was_not_in_the_original_is_reported(self):
        result = measure.measure(AFTER, AFTER + " 주말에는 저자 강연도 엽니다.")
        self.assertEqual(result["added"], ["주말에는 저자 강연도 엽니다."])

    def test_added_sentence_built_from_words_of_the_original_is_reported(self):
        added = "도서관은 3층에 새 좌석을 열었습니다."
        result = measure.measure(AFTER, f"{AFTER} {added}")
        self.assertEqual((result["added"], result["changed"]), ([added], 0))

    def test_deleted_sentence_whose_words_appear_elsewhere_is_reported(self):
        first, gone, last = "도서관은 새 열람실을 열었습니다.", "새 열람실은 3층에 있습니다.", "열람실 좌석은 40석입니다."
        result = measure.measure(f"{first} {gone} {last}", f"{first} {last}")
        self.assertEqual((result["deleted"], result["added"], result["changed"]), ([gone], [], 0))

    def test_sentence_stays_kept_when_the_wording_around_its_number_changes(self):
        result = measure.measure("좌석은 40석이 있습니다.", "좌석 40석을 두었습니다.")
        self.assertEqual(result["deleted"], [])

    def test_words_inserted_into_a_kept_sentence_count_as_changed(self):
        result = measure.measure("대출 신청은 금요일까지 받습니다.", "대출 신청은 회원 20명만 금요일까지 받습니다.")
        self.assertEqual((result["added"], result["changed"], result["total"]), ([], 2, 4))

    def test_spacing_fix_is_not_a_change(self):
        result = measure.measure("내일은 열람실을 열수없습니다.", "내일은 열람실을 열 수 없습니다.")
        self.assertEqual((result["changed"], result["deleted"], result["added"]), (0, [], []))

    def test_moved_sentence_is_neither_deleted_nor_new(self):
        first, second, third = "도서관은 새 열람실을 열었습니다.", "좌석은 40석입니다.", "주말에는 저자 강연도 엽니다."
        result = measure.measure(f"{first} {second} {third}", f"{second} {first} {third}")
        self.assertEqual((result["deleted"], result["added"], result["changed"]), ([], [], 0))
        self.assertEqual(len(result["moved"]), 1)

    def test_text_with_no_kept_sentence_has_no_rate(self):
        result = measure.measure("도서관은 새 열람실을 열었습니다.", "주말에는 저자 강연도 엽니다.")
        self.assertIsNone(result["rate"])
        self.assertIn("남은 문장 없음", measure.report(result))

    def test_same_ending_does_not_hide_a_replaced_sentence(self):
        result = measure.measure(
            "책은 금요일까지 반납해 주시기 바랍니다. 좌석은 40석입니다.",
            "소음을 양해해 주시기 바랍니다. 좌석은 40석입니다.",
        )
        self.assertEqual(len(result["deleted"]), 1)
        self.assertEqual(result["added"], ["소음을 양해해 주시기 바랍니다."])

    def test_sentence_of_one_letter_words_can_be_deleted_and_kept(self):
        result = measure.measure("좌석은 40석입니다. 안 됨.", "좌석은 40석입니다.")
        self.assertEqual(result["deleted"], ["안 됨."])
        same = measure.measure("네. 좌석은 40석입니다.", "네, 좌석은 40석입니다.")
        self.assertEqual((same["changed"], same["deleted"], same["added"]), (0, [], []))

    def test_number_changed_by_a_mark_alone_is_a_change(self):
        for old, new in (("3.5%", "35%"), ("-5도", "5도"), ("3~5일", "35일")):
            result = measure.measure(f"열람실 이용은 {old} 늘었습니다.", f"열람실 이용은 {new} 늘었습니다.")
            self.assertEqual((result["changed"], result["total"]), (1, 4), old)

    def test_symbol_change_is_a_change(self):
        for old, new in (("▲3.5%", "▼3.5%"), ("2, 3일", "23일"), ("a != b", "a == b")):
            result = measure.measure(f"열람실 이용은 {old} 늘었습니다.", f"열람실 이용은 {new} 늘었습니다.")
            self.assertTrue(result["changed"], old)

    def test_quotes_and_commas_alone_are_not_a_change(self):
        result = measure.measure('오늘, 열람실을 "열었습니다".', "오늘 열람실을 열었습니다.")
        self.assertEqual(result["changed"], 0)

    def test_moved_sentence_boundary_is_reported(self):
        result = measure.measure(
            "대출은 가능합니다. 7일 이내라면 연장도 가능합니다.",
            "대출은 가능합니다 7일 이내라면. 연장도 가능합니다.",
        )
        self.assertEqual(result["boundaries"], 2)

    def test_reversed_text_lists_no_deleted_or_new_sentence(self):
        result = measure.measure(
            "감사합니다. 도서관은 새 열람실을 열었습니다. 좌석은 40석입니다.",
            "좌석은 40석입니다. 도서관은 새 열람실을 열었습니다. 감사합니다.",
        )
        self.assertEqual((result["deleted"], result["added"], result["changed"]), ([], [], 0))
        self.assertEqual(len(result["moved"]), 2)

    def test_text_without_letters_is_unchanged_not_emptied(self):
        self.assertEqual(measure.measure("...", "...")["rate"], 0.0)

    def test_phrase_moved_to_another_sentence_does_not_read_as_unchanged(self):
        result = measure.measure(
            "대출 신청은 이번 주 금요일까지 받습니다. 결과는 게시판에 올립니다.",
            "대출 신청은 받습니다. 결과는 이번 주 금요일까지 게시판에 올립니다.",
        )
        self.assertTrue(result["changed"] or result["moved"])

    def test_two_names_swapped_inside_a_sentence_do_not_read_as_unchanged(self):
        # Short names come out as replaced words, long ones as moved text; either way it shows.
        for one, other in (("일반열람실은", "어린이실은"), ("디지털자료팀은", "시설관리과는")):
            result = measure.measure(
                f"{one} 좌석을 줄이기로 했고 {other} 좌석을 늘리기로 했습니다.",
                f"{other} 좌석을 줄이기로 했고 {one} 좌석을 늘리기로 했습니다.",
            )
            self.assertTrue(result["changed"] or result["moved"], one)

    def test_short_sentence_that_moved_is_not_deleted_and_new(self):
        result = measure.measure(
            "맞습니다. 도서관은 새 열람실을 열었습니다. 좌석은 40석입니다.",
            "도서관은 새 열람실을 열었습니다. 좌석은 40석입니다. 맞습니다.",
        )
        self.assertEqual((result["deleted"], result["added"], result["moved"]), ([], [], ["맞습니다."]))

    def test_removal_and_insertion_in_different_places_both_count(self):
        result = measure.measure(
            "도서관은 오늘 새 열람실을 열었습니다. 좌석은 40석입니다.",
            "도서관은 새 열람실을 열었습니다. 좌석은 모두 40석입니다.",
        )
        self.assertEqual((result["changed"], result["total"]), (2, 7))

    def test_stdin_form_needs_exactly_one_separator(self):
        code, out, _ = run_stdin(f"{BEFORE}\r\n=====\r\n{AFTER}\r\n")
        self.assertEqual(code, 0)
        self.assertIn("지운 문장 1개", out)
        for text in (BEFORE, f"{BEFORE}\n=====\n{AFTER}\n=====\n{AFTER}"):
            code, _, err = run_stdin(text)
            self.assertEqual(code, 2)
            self.assertIn("측정 실패", err)


if __name__ == "__main__":
    unittest.main()
