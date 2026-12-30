"""Measure the answers of a real model on questions whose correct source is known.

    uv run python -m evals.run            # needs a running model, see README.md
    uv run python -m evals.run --set held_out
    uv run python -m evals.run --show     # also print every answer

The prompts were tuned while looking at questions.json. The questions in held_out.json were
written afterwards and never used for tuning, so their score is the fairer one.

An answerable question passes when a verified statement cites the right section and quotes the
key fact. An unanswerable question passes when nothing is answered.
"""

import argparse
import asyncio
import json
import re
import time
from pathlib import Path

from footnote.answer import Answer, Answerer
from footnote.documents import load_passages
from footnote.model import ChatModel, ModelError

FOLDER = Path(__file__).parent


def is_correct(case: dict, answer: Answer) -> bool:
    if not case["sections"]:
        return not answer.found
    return any(
        s.passage.citation in case["sections"] and re.search(case["quote"], s.quote, re.IGNORECASE)
        for s in answer.statements
    )


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", choices=["questions", "held_out"], default="questions")
    parser.add_argument("--show", action="store_true", help="print every answer")
    parser.add_argument("--workers", type=int, default=2, help="questions asked at the same time")
    parser.add_argument("--only", default="", help="run the questions that contain this text")
    options = parser.parse_args()

    cases = json.loads((FOLDER / f"{options.set}.json").read_text(encoding="utf-8"))
    cases = [case for case in cases if options.only.casefold() in case["question"].casefold()]
    answerer = Answerer(load_passages(), ChatModel.from_environment())

    turns = asyncio.Semaphore(options.workers)

    async def ask(case: dict) -> Answer | ModelError:
        async with turns:
            try:
                return await answerer.answer(case["question"], case["language"])
            except ModelError as error:
                return error

    started = time.monotonic()
    answers = await asyncio.gather(*map(ask, cases))

    totals = {"answerable": [], "unanswerable": [], "right passage found": []}
    rejected = 0
    for case, answer in zip(cases, answers, strict=True):
        failed = isinstance(answer, ModelError)
        correct = not failed and is_correct(case, answer)
        totals["answerable" if case["sections"] else "unanswerable"].append(correct)
        if case["sections"]:
            searched = [] if failed else [p.citation for p in answer.searched]
            totals["right passage found"].append(any(c in case["sections"] for c in searched))
        print(f"{'pass' if correct else 'FAIL'}  [{case['language']}] {case['question']}")
        if failed:
            print(f"      model error: {answer}")
            continue
        rejected += answer.rejected
        if options.show or not correct:
            for s in answer.statements:
                print(f"      {s.text}\n        {s.passage.citation}: “{s.quote}”")

    print()
    for name, results in totals.items():
        print(f"{name}: {sum(results)}/{len(results)}")
    print(f"statements rejected by the checks: {rejected}")
    print(f"time: {time.monotonic() - started:.0f} s")


if __name__ == "__main__":
    asyncio.run(main())
