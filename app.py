"""Streamlit page. Run with: uv run streamlit run app.py"""

import os
import sqlite3
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from poker_decision_trainer import experiment, stats
from poker_decision_trainer.decision import ev_lost
from poker_decision_trainer.explain import Explanation, explain
from poker_decision_trainer.pictures import RED, SUITS, cards_html, range_html
from poker_decision_trainer.questions import CATEGORIES, Question
from poker_decision_trainer.quiz import (
    count_answers,
    load_answers,
    next_question,
    save_answer,
)

DB = Path(os.environ.get("TRAINER_DB", Path(__file__).parent / "data" / "answers.db"))

VIEWS = {
    "practice": "ฝึกอิสระ",
    "experiment": "การทดลอง",
    "stats": "ผลการฝึกของฉัน",
}
STAGES = {
    "pre": ("ข้อสอบก่อนฝึก (pre-test) ไม่มีเฉลย", experiment.TEST_SIZE),
    "practice": ("ช่วงฝึก มีเฉลยทุกข้อ", experiment.PRACTICE_SIZE),
    "post": ("ข้อสอบหลังฝึก (post-test) ไม่มีเฉลย", experiment.TEST_SIZE),
}
ACTIONS = {"call": "ตาม", "fold": "หมอบ"}
CATEGORY_NAMES = {
    "flush_draw": "ขาดอีกใบเป็นฟลัช (flush draw)",
    "straight_draw": "ขาดอีกใบเป็นสเตรท มีเลขที่ช่วยได้ 2 เลขขึ้นไป (straight draw)",
    "gutshot": "ขาดอีกใบเป็นสเตรท มีเลขที่ช่วยได้เลขเดียว (gutshot)",
    "overcards": "ยังไม่มีคู่ แต่ไพ่ทั้งสองใบสูงกว่าไพ่บนโต๊ะ (overcards)",
    "weak_pair": "มีคู่กับไพ่บนโต๊ะ แต่ไม่ใช่ใบสูงสุด (weak pair)",
    "top_pair": "มีคู่กับไพ่ใบสูงสุดบนโต๊ะ (top pair)",
    "overpair": "ถือคู่ที่สูงกว่าไพ่ทุกใบบนโต๊ะ (overpair)",
    "small_pair": "ถือคู่เล็ก แต่บนโต๊ะมีไพ่สูงกว่า (small pair)",
}
GROUP_NAMES = {
    "two_pair_plus": "สองคู่ หรือดีกว่า",
    "top_pair": "คู่กับไพ่ใบสูงสุดบนโต๊ะ หรือคู่ในมือที่สูงกว่านั้น",
    "lower_pair": "คู่ที่เล็กกว่านั้น",
    "flush_draw": "ยังไม่มีคู่ แต่ขาดอีกใบเป็นฟลัช",
    "nothing": "ยังไม่มีคู่ และไม่ได้รอฟลัช",
}
HAND_NAMES = {
    "Pair": "คู่",
    "Two Pair": "สองคู่",
    "Trips": "ตอง (เลขเดียวกัน 3 ใบ)",
    "Straight": "สเตรท (เลขเรียงกัน 5 ใบ)",
    "Flush": "ฟลัช (ดอกเดียวกัน 5 ใบ)",
    "Full House": "ฟูลเฮาส์ (ตองกับคู่)",
    "Quads": "โฟร์การ์ด (เลขเดียวกัน 4 ใบ)",
    "Straight Flush": "สเตรทฟลัช (เรียงกันและดอกเดียวกัน 5 ใบ)",
}


def main() -> None:
    st.set_page_config(page_title="Poker Decision Trainer", page_icon="🃏")
    view = st.sidebar.radio("เมนู", VIEWS, format_func=VIEWS.get)
    st.sidebar.caption("เครื่องมือฝึกนอกเวลาเล่น โจทย์สุ่มขึ้นเอง ไม่มีเงินจริง")
    if st.session_state.get("view") != view:
        clear_question()  # so its timer does not run while another page is open
        st.session_state.view = view

    now = experiment.progress(DB)
    if view == "stats":
        show_stats(now)
    elif view == "practice":
        if now.running:
            st.info("ระหว่างการทดลองจะฝึกอิสระไม่ได้ ไปต่อที่เมนู \"การทดลอง\"")
        else:
            show_quiz(None)
    elif now.stage == "done" and not st.session_state.get("answer"):
        st.success("การทดลองครบแล้ว ดูผลด้วย: uv run python scripts/analyse_experiment.py")
    elif now.started or st.session_state.get("ready"):
        show_quiz(now)
    else:
        show_start()


def show_start() -> None:
    st.subheader("การทดลอง: ฝึกแล้วเก่งขึ้นไหม")
    st.markdown(
        f"1. **ข้อสอบก่อนฝึก (pre-test)** {experiment.TEST_SIZE} ข้อ ไม่มีเฉลย\n"
        f"2. **ช่วงฝึก** {experiment.PRACTICE_SIZE} ข้อ มีเฉลยทุกข้อ"
        " ฝึกแค่ 4 จาก 8 หมวด ซึ่งโปรแกรมสุ่มให้\n"
        f"3. **ข้อสอบหลังฝึก (post-test)** {experiment.TEST_SIZE} ข้อใหม่ ไม่มีเฉลย\n\n"
        "จากนั้นดูว่าหมวดที่ได้ฝึกดีขึ้นมากกว่าหมวดที่ไม่ได้ฝึกหรือไม่\n\n"
        "พักแล้วกลับมาทำต่อได้ทุกเมื่อ แต่เมื่อเริ่มแล้วจะเริ่มใหม่ไม่ได้"
        " และจะฝึกอิสระไม่ได้จนกว่าจะจบ"
    )
    agreed = st.checkbox(
        "ฉันอ่านแผน (ANALYSIS_PLAN.md) และ push ขึ้น GitHub แล้ว และจะไม่แก้แผนหลังจากนี้"
    )
    st.button(
        "เริ่มข้อสอบก่อนฝึก",
        type="primary",
        disabled=not agreed,
        on_click=lambda: st.session_state.update(ready=True),
    )


def show_quiz(now: experiment.Progress | None) -> None:
    """Ask one question, from the experiment if `now` is given."""
    state = st.session_state
    if "question" not in state:
        with st.spinner("กำลังสุ่มโจทย์..."):
            if now:
                state.question = experiment.next_question(DB, now)
                state.stage, state.number = now.stage, now.answered + 1
            else:
                state.question = next_question(DB)
                state.stage = "practice"
                state.number = count_answers(DB, "practice") + 1
        state.answer = state.shown_at = None

    if now:
        name, size = STAGES[state.stage]
        st.caption(name)
        st.subheader(f"ข้อที่ {state.number} จาก {size}")
    else:
        st.subheader(f"ข้อที่ {state.number}")
    if notice := state.pop("notice", None):
        st.warning(notice)
    show_question(state.question)
    if state.answer:
        show_feedback(state.question, state.answer)
        st.button("ข้อต่อไป", type="primary", on_click=clear_question)
    else:
        show_form(state.question)
        if state.shown_at is None:
            state.shown_at = time.monotonic()


def show_question(question: Question) -> None:
    hand, board = st.columns(2)
    hand.markdown("**ไพ่ในมือฉัน**")
    hand.html(cards_html(question.hero))
    board.markdown("**ไพ่บนโต๊ะ** (ใช้ร่วมกันทั้งสองคน)")
    board.html(cards_html(question.board))
    left = 5 - len(question.board.split())
    st.caption(f"จะเปิดไพ่บนโต๊ะอีก {left} ใบ แล้วเทียบไพ่ 5 ใบที่ดีที่สุดของแต่ละคน")

    pot, bet = st.columns(2)
    pot.metric("เงินใน pot ก่อนเขาลง", question.pot)
    bet.metric("เขาลงเพิ่ม (ฉันต้องจ่ายเท่านี้ถ้าตาม)", question.bet)

    st.markdown(f"**คู่แข่งน่าจะถืออะไร**  \n{villain_text(question)}")
    with st.expander("ตารางไพ่ที่เขาอาจถือ (เหมือนกันทุกข้อ)", expanded=True):
        st.html(range_html())
        st.caption(
            "แต่ละช่องคือไพ่สองใบในมือเขา เช่น ช่อง AK สีเขียวคือ A กับ K ดอกเดียวกัน"
            " ตารางนี้เป็นข้อสมมติของโปรแกรม ไม่ใช่วิธีเล่นที่ดีที่สุด"
        )


def villain_text(question: Question) -> str:
    start = "เริ่มจากไพ่ช่องที่มีสีในตาราง"
    top = max(question.board.split(), key=lambda card: "23456789TJQKA".index(card[0]))
    top = top[0].replace("T", "10")
    higher_pair = "" if top == "A" else f"ถือคู่ที่สูงกว่า {top} หรือ"
    return {
        "any": f"{start} ข้อนี้เขาลงเงินด้วยไพ่ทุกแบบในนั้น ไม่ว่าจะเข้ากับไพ่บนโต๊ะหรือไม่",
        "pair_or_draw": f"{start} แต่ข้อนี้เขาลงเงินเฉพาะเมื่อมีคู่หรือดีกว่า"
        " หรือมีไพ่ดอกเดียวกันแล้ว 4 ใบ (ขาดอีกใบเป็นฟลัช)",
        "top_pair_plus": f"{start} แต่ข้อนี้เขาลงเงินเฉพาะเมื่อมีคู่ {top}"
        f" (ใบสูงสุดบนโต๊ะ) หรือดีกว่า เช่น {higher_pair}มีสองคู่",
    }[question.villain.name]


def show_form(question: Question) -> None:
    # Keys include the seed so that every question starts with empty inputs.
    seed = question.seed
    with st.form(f"form_{seed}", enter_to_submit=False):
        st.number_input(
            "1. ถ้าเปิดไพ่จนครบ ฉันมีโอกาสชนะกี่ % (0-100)",
            0,
            100,
            None,
            key=f"equity_{seed}",
        )
        st.caption("เรียกว่า equity ถ้าเสมอให้นับเป็นชนะครึ่งหนึ่ง")
        st.radio(
            f"2. จะจ่าย {question.bet} เพื่อสู้ต่อ (ตาม) หรือทิ้งไพ่ (หมอบ)",
            ACTIONS,
            index=None,
            format_func=ACTIONS.get,
            horizontal=True,
            key=f"action_{seed}",
        )
        st.number_input(
            "3. มั่นใจกี่ % ว่าข้อ 2 ตัดสินใจถูก (50-100)",
            50,
            100,
            None,
            key=f"confidence_{seed}",
        )
        st.caption("50 = เดาล้วนๆ และ 100 = แน่ใจเต็มที่")
        st.form_submit_button(
            "ส่งคำตอบ", type="primary", on_click=submit, args=(seed,)
        )


def submit(seed: int) -> None:
    state = st.session_state
    if "question" not in state or state.question.seed != seed or state.answer:
        return  # a double click must not answer the next question
    seconds = time.monotonic() - state.shown_at
    equity, action, confidence = (
        state[f"{name}_{seed}"] for name in ("equity", "action", "confidence")
    )
    if equity is None or action is None or confidence is None:
        state.notice = "กรุณาตอบให้ครบทั้ง 3 ข้อ"
        return
    mode = "practice" if state.stage == "practice" else "test"
    try:
        save_answer(
            DB,
            mode,
            state.question,
            equity_guess=equity / 100,
            action=action,
            confidence=confidence / 100,
            seconds=seconds,
        )
    except sqlite3.IntegrityError:
        state.notice = "ข้อก่อนหน้านี้ตอบไปแล้วในหน้าต่างอื่น จึงไม่ได้บันทึกซ้ำ"
        clear_question()
        return
    if mode == "practice":
        state.answer = {"equity": equity, "action": action, "confidence": confidence}
    else:
        clear_question()


def clear_question() -> None:
    st.session_state.pop("question", None)
    st.session_state.pop("answer", None)


def show_feedback(question: Question, answer: dict) -> None:
    lost = ev_lost(answer["action"], question.ev_call)
    chosen, best = ACTIONS[answer["action"]], ACTIONS[question.correct_action]
    if answer["action"] == question.correct_action:
        st.success(f"ตัดสินใจถูก: ข้อนี้ควร{best}")
    else:
        st.error(f"ตัดสินใจพลาด: คุณเลือก{chosen} แต่ข้อนี้ควร{best}")

    equity, break_even, loss = st.columns(3)
    equity.metric("โอกาสชนะจริง (equity)", f"{question.equity:.1%}")
    break_even.metric("ต้องชนะอย่างน้อย", f"{question.break_even:.1%}")
    loss.metric("เสียไปเฉลี่ย (EV)", f"{lost:.1f}")
    st.caption(
        "\"เสียไปเฉลี่ย\" คือถ้าเจอสถานการณ์นี้ซ้ำหลายๆ ครั้ง"
        " ตัวเลือกของคุณแย่กว่าตัวเลือกที่ดีที่สุดครั้งละเท่าไร"
    )

    error = answer["equity"] - question.equity * 100
    side = "สูงไป" if error > 0 else "ต่ำไป"
    st.markdown(
        f"- คุณกะโอกาสชนะไว้ {answer['equity']}% {side} {abs(error):.1f} จุด\n"
        f"- โจทย์แบบนี้คือ: {CATEGORY_NAMES[question.category]}"
    )
    implied = "call" if answer["equity"] / 100 > question.break_even else "fold"
    if implied != answer["action"]:
        st.info(
            f"สองคำตอบของคุณขัดกัน: คุณกะว่าชนะ {answer['equity']}%"
            f" และข้อนี้ต้องชนะอย่างน้อย {question.break_even:.1%} ถึงจะคุ้ม"
            f" ถ้าเชื่อที่กะไว้ควร{ACTIONS[implied]} แต่คุณเลือก{chosen}"
        )
    show_solution(question)


def show_solution(question: Question) -> None:
    solution = explain(question)
    bet, total = question.bet, question.pot + 2 * question.bet
    st.markdown("#### วิธีคิดข้อนี้")
    st.markdown(
        "**1. ต้องชนะกี่ % ถึงจะคุ้ม (จุดคุ้มทุน)**\n\n"
        f"ถ้าตาม คุณจ่าย {bet} และเงินรวมจะเป็น {question.pot} (เดิม) + {bet} (เขา)"
        f" + {bet} (คุณ) = {total}\n\n"
        f"ต้องชนะอย่างน้อย {bet} ÷ {total} = **{question.break_even:.1%}**"
    )

    ties = f" เสมอ {solution.ties} มือ (นับครึ่ง)" if solution.ties else ""
    st.markdown(
        "**2. กะโอกาสชนะในใจ**\n\n"
        f"ถ้าเปิดไพ่เทียบกันตอนนี้ คุณชนะ {solution.wins} จาก {solution.hands} มือ"
        f"ที่เขาอาจถือ{ties} คิดเป็นราว **{solution.ahead}%** แต่ยังจะเปิดไพ่อีก"
        f" {solution.cards_to_come} ใบ ผลจึงพลิกได้"
    )
    with st.expander(f"{solution.wins} จาก {solution.hands} มาจากไหน"):
        show_count(solution)
    lines = []
    percent = 2 * solution.cards_to_come
    if solution.ahead < 100:
        listed = sum(len(text.split()) for text in solution.outs.values())
        lines.append("ไพ่ที่ช่วยให้คุณพลิกจากแพ้เป็นชนะ (เรียกว่า outs):\n")
        for hand, text in solution.outs.items():
            lines.append(f"- ได้{HAND_NAMES.get(hand, hand)}: {cards(text)}")
        lines.append(
            f"- รวม {listed} ใบ แต่ช่วยได้หรือไม่ขึ้นกับว่าเขาถืออะไร"
            f" เฉลี่ยแล้วช่วยได้ราว {solution.hero_outs} ใบ\n"
        )
        lines.append(
            f"**ถ้าตอนนี้แพ้อยู่:** {solution.hero_outs} ใบ ใบละราว {percent}%"
            f" → โอกาสชนะราว {solution.behind_equity}%\n"
        )
    if solution.ahead > 0:
        lines.append(
            f"**ถ้าตอนนี้ชนะอยู่:** เขามีไพ่ที่พลิกกลับมาชนะราว"
            f" {solution.villain_outs} ใบ ใบละราว {percent}%"
            f" → โอกาสชนะของคุณเหลือราว {solution.ahead_equity}%\n"
        )
    if 0 < solution.ahead < 100:
        lines.append(
            f"รวมสองกรณี: {solution.ahead}% × {solution.ahead_equity}%"
            f" + {100 - solution.ahead}% × {solution.behind_equity}%"
            f" ≈ **{solution.estimate}%**"
        )
    else:
        lines.append(f"สรุปโอกาสชนะราว **{solution.estimate}%**")
    st.markdown("\n".join(lines))
    if solution.cards_to_come == 2 and max(solution.hero_outs, solution.villain_outs) > 8:
        st.caption(
            "ถ้ามีมากกว่า 8 ใบ การคิดใบละ 4% จะสูงเกินจริง"
            " จึงลดลง 1 จุดต่อทุกใบที่เกิน 8"
        )

    rows = "\n".join(
        f"| {GROUP_NAMES[group.name]} | {group.share:.0%} | {group.equity:.0%} |"
        for group in solution.groups
    )
    st.markdown(
        "**3. โอกาสชนะจริง**\n\n"
        "โปรแกรมลองไพ่ทุกแบบที่เป็นไปได้ แล้วแยกตามสิ่งที่เขาถืออยู่ตอนนี้\n\n"
        "| เขาถือ | พบบ่อยแค่ไหน | คุณมีโอกาสชนะ |\n|---|---|---|\n"
        f"{rows}\n\n"
        f"เฉลี่ยโดยให้แบบที่พบบ่อยมีน้ำหนักมากกว่า = **{question.equity:.1%}**"
    )
    result = "ได้กำไร" if question.ev_call > 0 else "ขาดทุน"
    compare = "มากกว่า" if question.ev_call > 0 else "น้อยกว่า"
    st.markdown(
        "**4. ตัดสินใจ**\n\n"
        f"โอกาสชนะ {question.equity:.1%} {compare}ที่ต้องการ {question.break_even:.1%}"
        f" จึงควร **{ACTIONS[question.correct_action]}**\n\n"
        f"ถ้าตาม จะ{result}เฉลี่ยครั้งละ {abs(question.ev_call):.1f}"
        f" ({question.equity:.3f} × {total} − {bet} = {question.ev_call:+.1f})"
        " ส่วนหมอบได้ 0 เสมอ"
    )


def show_count(solution: Explanation) -> None:
    unused = solution.starting_hands - solution.seen - solution.hands
    rows = "\n".join(
        f"| {GROUP_NAMES[g.name]} | {g.wins} | {g.ties} | {g.losses} |"
        for g in solution.groups
    )
    losses = solution.hands - solution.wins - solution.ties
    st.markdown(
        f"**{solution.hands} มือที่เขาอาจถือ** = {solution.starting_hands}"
        f" − {solution.seen} − {unused}\n"
        f"- {solution.starting_hands}: ไพ่สองใบทุกแบบในช่องสีของตาราง โดยหนึ่งช่องนับได้"
        " 6 แบบ (คู่), 4 แบบ (ดอกเดียวกัน) หรือ 12 แบบ (คนละดอก)\n"
        f"- {solution.seen}: แบบที่ใช้ไพ่ในมือคุณหรือบนโต๊ะ เขาจึงถือไม่ได้\n"
        f"- {unused}: แบบที่เขาจะไม่ลงเงินในข้อนี้\n\n"
        "**ถ้าเปิดไพ่ตอนนี้ คุณ...**\n\n"
        "| เขาถือ | ชนะ | เสมอ | แพ้ |\n|---|---|---|---|\n"
        f"{rows}\n"
        f"| **รวม** | **{solution.wins}** | **{solution.ties}** | **{losses}** |"
    )


def show_stats(now: experiment.Progress) -> None:
    st.subheader("ผลการฝึกของฉัน")
    answers = load_answers(DB, "practice")
    if not answers:
        st.info("ยังไม่มีผล ลองตอบโจทย์ในเมนู \"ฝึกอิสระ\" ก่อน")
        return
    summary = stats.summarise(answers)
    st.caption(f"จากคำตอบ {summary.n} ข้อ")
    if summary.n < 30:
        st.warning(
            f"มีแค่ {summary.n} ข้อ ตัวเลขยังแกว่งตามโชคมาก อย่าเพิ่งสรุปอะไรจากหน้านี้"
        )

    st.markdown("#### กะโอกาสชนะแม่นแค่ไหน")
    bias, rmse = st.columns(2)
    bias.metric("กะสูงหรือต่ำไปโดยเฉลี่ย (bias)", f"{summary.bias * 100:+.1f} จุด")
    rmse.metric("มักพลาดราว (RMSE)", f"{summary.rmse * 100:.1f} จุด")
    st.caption(
        "Bias เป็นบวกแปลว่ามักกะสูงไป เป็นลบแปลว่ามักกะต่ำไป"
        " ส่วน RMSE บอกว่าแต่ละข้อมักห่างจากค่าจริงกี่จุด ไม่ว่าสูงหรือต่ำ"
        " โดยข้อที่พลาดมากมีน้ำหนักมากกว่า"
    )

    st.markdown("#### ตัดสินใจตามหรือหมอบถูกแค่ไหน")
    accuracy, lost = st.columns(2)
    accuracy.metric("ตัดสินใจถูก", f"{summary.accuracy:.0%}")
    lost.metric("เสียไปเฉลี่ยต่อข้อ (EV)", f"{summary.ev_lost:.1%} ของ pot")
    st.caption(
        f"ควรทำได้มากกว่า {stats.CUE_ONLY_ACCURACY:.0%} เพราะคนที่ไม่ดูไพ่เลย"
        " ดูแค่ว่าเขาลงเงินเท่าไรและลงด้วยไพ่แบบไหน ก็เดาถูกได้ราวนั้นแล้ว"
        " ส่วนเงินที่เสียเทียบกับ pot ก่อนเขาลง"
    )

    st.markdown("#### ความมั่นใจตรงกับความจริงไหม (calibration)")
    st.metric("คะแนนความมั่นใจ ยิ่งต่ำยิ่งดี (Brier score)", f"{summary.brier:.3f}")
    st.caption(
        "0 คือมั่นใจเต็มที่และถูกทุกข้อ"
        f" ถ้าตอบว่ามั่นใจ 50% ทุกข้อจะได้ {stats.COIN_FLIP_BRIER}"
        " คำนวณจากค่าเฉลี่ยของ (ความมั่นใจ − ผล)² โดยผลเป็น 1 ถ้าถูก และ 0 ถ้าผิด"
    )
    st.altair_chart(calibration_chart(stats.calibration(answers)))
    st.caption(
        "จุดบนเส้นประ = มั่นใจพอดี ต่ำกว่าเส้น = มั่นใจเกินจริง สูงกว่าเส้น = มั่นใจน้อยไป"
        " เส้นตั้งคือช่วงที่ค่าจริงน่าจะอยู่ (95%) ถ้ายังพาดเส้นประ แปลว่าข้อมูลยังบอกไม่ได้"
    )

    st.markdown("#### โจทย์แบบไหนที่ยังอ่อน")
    allowed = list(CATEGORIES)
    if now.stage == "practice":
        allowed = [pair.practised for pair in experiment.assign(now.pre)]
    weights = stats.practice_weights(answers, allowed)
    st.dataframe(
        pd.DataFrame(
            {
                "แบบโจทย์": CATEGORY_NAMES[name],
                "ถูก / ทั้งหมด": f"{p.correct} / {p.n}",
                "น่าจะตอบถูก": f"{p.mean:.0%}",
                "ค่าจริงน่าจะอยู่ใน (95%)": f"{p.low:.0%} ถึง {p.high:.0%}",
                "โอกาสเจอข้อต่อไป": f"{weights.get(name, 0):.0%}",
            }
            for name, p in sorted(
                stats.by_category(answers).items(), key=lambda item: item[1].mean
            )
        ),
        hide_index=True,
    )
    st.caption(
        "แบบที่เพิ่งตอบไม่กี่ข้อจะอยู่ใกล้ 50% และมีช่วงกว้าง เพราะข้อมูลยังน้อย"
        " โปรแกรมจะออกแบบที่คุณอ่อนให้บ่อยขึ้น ตามคอลัมน์ขวาสุด"
        " (คำนวณด้วย Beta-Binomial โดยเริ่มจากถือว่าโอกาสตอบถูกเป็นเท่าไรก็ได้เท่าๆ กัน)"
    )
    st.info(
        "หน้านี้ใช้หาจุดอ่อน แต่ใช้วัดว่าเก่งขึ้นไม่ได้ เพราะโปรแกรมออกแบบที่คุณอ่อนให้บ่อยกว่า"
        " ผลข้อสอบก่อนและหลังฝึกจะดูได้เมื่อการทดลองจบ"
    )


def calibration_chart(bins: list[stats.CalibrationBin]) -> alt.LayerChart:
    data = pd.DataFrame(
        {
            "confidence": b.confidence,
            "accuracy": b.observed.correct / b.observed.n,
            "low": b.observed.low,
            "high": b.observed.high,
            "n": b.observed.n,
        }
        for b in bins
    )
    x = alt.X(
        "confidence:Q",
        title="ความมั่นใจที่ตอบ",
        scale=alt.Scale(domain=[0.48, 1.02], nice=False),
        axis=alt.Axis(format="%", values=[0.5, 0.6, 0.7, 0.8, 0.9, 1], grid=False),
    )
    y_scale = alt.Scale(domain=[0, 1])
    points = alt.Chart(data).encode(
        x=x,
        tooltip=[
            alt.Tooltip("confidence:Q", title="มั่นใจเฉลี่ย", format=".0%"),
            alt.Tooltip("accuracy:Q", title="ถูกจริง", format=".0%"),
            alt.Tooltip("low:Q", title="ช่วง 95% ล่าง", format=".0%"),
            alt.Tooltip("high:Q", title="ช่วง 95% บน", format=".0%"),
            alt.Tooltip("n:Q", title="จำนวนข้อ"),
        ],
    )
    perfect = (
        alt.Chart(pd.DataFrame({"confidence": [0.5, 1], "accuracy": [0.5, 1]}))
        .mark_line(color="#898781", strokeDash=[5, 4], strokeWidth=2)
        .encode(x=x, y=alt.Y("accuracy:Q", scale=y_scale))
    )
    interval = points.mark_rule(color="#3987e5", strokeWidth=2).encode(
        y=alt.Y(
            "low:Q",
            title="สัดส่วนที่ตัดสินใจถูก",
            scale=y_scale,
            axis=alt.Axis(format="%", tickCount=5),
        ),
        y2="high:Q",
    )
    dots = points.mark_circle(color="#3987e5", size=120, opacity=1).encode(
        y="accuracy:Q"
    )
    return (perfect + interval + dots).properties(height=320)


def cards(text: str) -> str:
    """Cards inside a sentence, as Markdown."""
    return " ".join(
        f"{rank.replace('T', '10')}"
        + (f":red[{SUITS[suit]}]" if suit in RED else SUITS[suit])
        for rank, suit in text.split()
    )


main()
