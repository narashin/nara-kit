# Figma change marking

Read this before a Figma export (`references/pack-contract.md` §7) writes into a destination file that already exists. It wraps the pack's `procedure`: the branch (section 1) comes before the procedure runs, the marks (sections 2 to 4) come after. A brand-new screen in that file gets the branch and skips the marks, because the review shows the whole frame as added. A brand-new file needs neither.

Why it exists: Figma's own version history shows that a frame was edited, not which component moved or what was removed, so colleagues miss changes. A reader needs three things this procedure leaves behind: where the change is (marks on the canvas), what changed and since when (a dated summary), and what to build (node annotations an implementer's agent reads over MCP).

## 1. Branch first, never edit the main file

Create a branch with the Figma MCP `create_branch` tool before any write, and run the pack's procedure inside the branch file key it returns.

- Name: `<YYYY-MM-DD> <screen name>: <one-line change summary>`, in the screen's copy language. Example: `2026-03-14 주문 목록: 필터 오른쪽으로, 배송 안내 삭제`.
- The branch is the baseline. Its review ("Review and merge changes") shows every changed frame before and after, so no version needs saving. The Plugin API's `saveVersionHistoryAsync` fails under MCP ("not yet supported") and the REST API cannot create versions, so do not try.
- One open branch per screen. If one is already open for this screen, ask whether to merge or close it first; two open branches on one screen conflict at merge.
- Merging is the human's step: the person who decides the screen approves the review, then someone merges. There is no MCP merge tool; never claim the change is in the main file before that. Merge = agreed = implementers may start, because implementers read the main file.
- `create_branch` needs an Organization or Enterprise plan. If it fails, stop and tell the user. Fallback on their yes: before editing, copy the current screen to a page named for change records (`변경 기록` / `Change log`) as `<YYYY-MM-DD HH:MM> <screen name> (before)`, then edit the main file. Readers compare the two frames by eye; say so.
- Every change goes through a branch, a fix that only corrects the drawing (a clipped label, a wrong icon colour) included. Do not decide on your own that a change is small enough for the main file. Edit the main file directly only when the user says so for that change; then skip the branch and the marks, and say in the report that the main file changed without a review.

## 2. Remove the previous marks

The branch starts with whatever marks the last change left. Before adding new ones, delete that screen's previous memo frames (section 4) and clear every annotation in the change category on the screen's nodes. Marks describe one change, never a history.

## 3. Annotate the changed nodes

Dev Mode annotations are the implementer's channel: `get_design_context` returns them as `data--annotations` and tells the agent not to ignore them, so the agent treats them as build instructions.

- Write the final state first, the change in parentheses with the date: `필터 패널은 주문 목록 오른쪽에 둔다. (2026-03-14 변경: 왼쪽에서 옮김)`. A bare change log ("moved left to right") reads as an instruction to move something.
- Use one annotation category for changes (`변경` / `Change`, yellow). Create it once with `figma.annotations.addAnnotationCategoryAsync` if missing.
- Use `label`, not `labelMarkdown`: markdown comes back escaped (`****\[1\]`). Assign a fresh array; an annotation read back carries both fields and the setter rejects it.
- A removed node cannot carry a note. Annotate its parent: `<what> 은 두지 않는다. (<date> 변경: 삭제)`.
- Also annotate the screen frame with a one-sentence summary of the whole change. It serves people in Dev Mode only: a large screen comes back from `get_design_context` as a sparse structure response with no annotations, so implementers' agents see notes only on the child nodes they read next.

## 4. Mark positions and summarize on the canvas

Both are top-level siblings of the screen frame, never its children, so a read of the screen node (the usual implementer path) contains neither. Name both with a memo prefix that says what they are: a name like "not for implementation" reads as if the change itself should not be built.

- **Change positions**: a frame the size of the screen, placed exactly over it, no fill, not clipping, then `locked = true` so clicks reach the screen. Inside: a dashed outline (accent stroke, 2px, dash 6/4, 4px outset) around each changed node, and a numbered circle (28px, accent fill, white bold number) at its top-left. For a removal, put the number where the removed node was. Name: `디자인 메모 / <YYYY-MM-DD> 변경 위치`.
- **Change summary**: an auto-layout frame 80px to the right of the screen, light accent fill, accent stroke. Lines: title `<YYYY-MM-DD> 변경`; the branch name and that the review shows the before; one line per change, numbered like the circles, kind first (`이동`, `추가`, `삭제`, `변경`) and `from → to`; last, that Dev Mode carries the same content as node annotations. Name: `디자인 메모 / <YYYY-MM-DD> 변경 요약`.
- Both stay after the merge, while implementers need them, and go when the implementer marks the screen Completed (section 6) or the next change replaces them (section 2), whichever comes first. Their remaining risk is an implementer reading the whole page instead of the screen; the memo prefix is the guard.

Pick the memo text font from `listAvailableFontsAsync` first: a pack's product font may not load under MCP, and memo text does not need to match it.

## 4a. Ready for dev is the merger's click

Dev Mode lists screens marked Ready for dev for implementers, and Figma turns a Ready screen to Changed by itself when it is edited later. The MCP cannot set it: `node.devStatus = ...` throws "set node.devStatus is not yet supported" (reading works). So do not try; the report hands the step to the person who merges: after merging, in the main file, select each changed or added screen's top-level frame (or its section) and click Mark as ready for dev next to the frame's label on the canvas, or in Dev Mode. It is not in the right-click menu. Memo frames (section 4) get no status. Marking Completed after implementation is the implementer's call.

## 5. Verify, then report

- Screenshot the screen in the branch, plus the position frame alone, and check every number sits on its change.
- Read one changed node with `get_design_context` and confirm its annotation text comes back.
- Report the branch link, the numbered change list, that merging is waiting on review, and which screens to mark Ready for dev after the merge (section 4a). Do not say the main file changed.

## 6. Clear the marks once the screen is Completed

The implementer marks a screen Completed when it is built. From then on its marks only describe history, so the design's author clears them; run this when the user asks for it.

- Find the targets by reading, not by asking: in the main file, list top-level screens whose `devStatus` is `COMPLETED` and that still have a `디자인 메모 / ...` frame next to them or a change-category annotation on any node. Reading `devStatus` works over MCP.
- Clear them in a dated branch like any other change (section 1), named `<YYYY-MM-DD> <screen name>: 변경 표시 정리`: delete the memo frames (section 4) and remove every change-category annotation on the screen's nodes, keeping annotations in other categories. Add no new marks.
- Report the branch link and the cleared screens. Whether deleting annotations flips a Completed screen to Changed after the merge is not yet verified; check its `devStatus` in the main file after the merge and tell the user if it changed.
