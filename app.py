"""Streamlit page. Run with: uv run streamlit run app.py"""

import os
import sqlite3
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from poker_decision_trainer import stats
from poker_decision_trainer.decision import ev_lost
from poker_decision_trainer.explain import explain
from poker_decision_trainer.questions import Question
from poker_decision_trainer.quiz import (
    count_answers,
    load_answers,
    next_question,
    save_answer,
)
from poker_decision_trainer.villain import STARTING_RANGE

DB = Path(os.environ.get("TRAINER_DB", Path(__file__).parent / "data" / "answers.db"))

VIEWS = {
    "practice": "ฝึก (เฉลยทุกข้อ)",
    "test": "ทดสอบ (ไม่เฉลย)",
    "stats": "สถิติจากโหมดฝึก",
}
ACTIONS = {"call": "ตาม (call)", "fold": "หมอบ (fold)"}
CATEGORY_NAMES = {
    "flush_draw": "รอฟลัช (flush draw)",
    "straight_draw": "รอสเตรทสองทาง (straight draw)",
    "gutshot": "รอสเตรททางเดียว (gutshot)",
    "overcards": "ไพ่สูงสองใบ ยังไม่มีคู่ (overcards)",
    "weak_pair": "คู่ที่ไม่ใช่คู่บนสุด (weak pair)",
    "top_pair": "คู่บนสุดของกองกลาง (top pair)",
    "overpair": "คู่ในมือที่สูงกว่ากองกลาง (overpair)",
    "small_pair": "คู่เล็กเจอไพ่สูง (small pair)",
}
VILLAIN_TEXT = {
    "any": "ลงเงินด้วยทุกมือในช่วงไพ่เริ่มต้น",
    "pair_or_draw": "ลงเงินเฉพาะมือที่มีคู่ขึ้นไป หรือรอฟลัช",
    "top_pair_plus": "ลงเงินเฉพาะมือที่มีคู่บนสุดของกองกลางขึ้นไป",
}
GROUP_NAMES = {
    "two_pair_plus": "สองคู่ขึ้นไป",
    "top_pair": "คู่บนสุดของกองกลาง หรือคู่ในมือที่สูงกว่า",
    "lower_pair": "คู่ที่ต่ำกว่านั้น",
    "flush_draw": "รอฟลัช ยังไม่มีคู่",
    "nothing": "ยังไม่มีคู่ และไม่ได้รอฟลัช",
}
HAND_NAMES = {
    "Pair": "คู่",
    "Two Pair": "สองคู่",
    "Trips": "ตอง",
    "Straight": "สเตรท",
    "Flush": "ฟลัช",
    "Full House": "ฟูลเฮาส์",
    "Quads": "โฟร์การ์ด",
    "Straight Flush": "สเตรทฟลัช",
}
SUITS = {"s": "♠", "h": ":red[♥]", "d": ":red[♦]", "c": "♣"}


def main() -> None:
    st.set_page_config(page_title="Poker Decision Trainer", page_icon="🃏")
    state = st.session_state
    mode = st.sidebar.radio("โหมด", VIEWS, format_func=VIEWS.get)
    if mode == "stats":
        clear_question()  # so its timer does not run while this page is open
        show_stats()
        return

    if state.get("mode") != mode or "question" not in state:
        with st.spinner("กำลังสุ่มโจทย์..."):
            question = next_question(DB, mode)
        state.mode, state.question = mode, question
        state.answer = state.shown_at = None

    question, answer = state.question, state.answer
    answered = count_answers(DB, mode)
    st.sidebar.write(f"ตอบแล้ว {answered} ข้อ")
    st.sidebar.caption("เครื่องมือฝึกนอกเวลาเล่น โจทย์สุ่มขึ้นเอง ไม่มีเงินจริง")

    st.subheader(f"ข้อที่ {answered if answer else answered + 1}")
    if notice := state.pop("notice", None):
        st.warning(notice)
    show_question(question)
    if answer:
        show_feedback(question, answer)
        st.button("ข้อต่อไป", type="primary", on_click=clear_question)
    else:
        show_form(question)
        if state.shown_at is None:
            state.shown_at = time.monotonic()


def show_question(question: Question) -> None:
    hand, board = st.columns(2)
    hand.caption("ไพ่ของฉัน")
    hand.markdown(f"## {cards(question.hero)}")
    board.caption("ไพ่กองกลาง")
    board.markdown(f"## {cards(question.board)}")

    pot, bet = st.columns(2)
    pot.metric("Pot ก่อนคู่แข่งลง", question.pot)
    bet.metric("คู่แข่งลง (ฉันต้องจ่ายเท่ากันถ้าตาม)", question.bet)

    st.markdown(f"**ช่วงไพ่ที่สมมติให้คู่แข่ง:** {VILLAIN_TEXT[question.villain.name]}")
    st.caption(f"ช่วงไพ่เริ่มต้น: {STARTING_RANGE}  \nเป็นสมมติฐาน ไม่ใช่ GTO")


def show_form(question: Question) -> None:
    # Keys include the seed so that every question starts with empty inputs.
    seed = question.seed
    with st.form(f"form_{seed}", enter_to_submit=False):
        st.number_input(
            "1. Equity ของฉันกี่ %", 0, 100, None, key=f"equity_{seed}"
        )
        st.radio(
            "2. ตามหรือหมอบ",
            ACTIONS,
            index=None,
            format_func=ACTIONS.get,
            horizontal=True,
            key=f"action_{seed}",
        )
        st.number_input(
            "3. มั่นใจกี่ % ว่าตัดสินใจถูก (50-100)",
            50,
            100,
            None,
            key=f"confidence_{seed}",
        )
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
    try:
        save_answer(
            DB,
            state.mode,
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
    if state.mode == "practice":
        state.answer = {"equity": equity, "action": action, "confidence": confidence}
    else:
        clear_question()


def clear_question() -> None:
    st.session_state.pop("question", None)


def show_feedback(question: Question, answer: dict) -> None:
    lost = ev_lost(answer["action"], question.ev_call)
    chosen = ACTIONS[answer["action"]]
    if answer["action"] == question.correct_action:
        st.success(f"ตัดสินใจถูก: {chosen}")
    else:
        st.error(f"ตัดสินใจพลาด: {chosen}")

    equity, break_even, loss = st.columns(3)
    equity.metric("Equity จริง", f"{question.equity:.1%}")
    break_even.metric("จุดคุ้มทุน", f"{question.break_even:.1%}")
    loss.metric("EV ที่เสียไป", f"{lost:.1f}")

    error = answer["equity"] - question.equity * 100
    side = "สูงกว่า" if error > 0 else "ต่ำกว่า"
    st.markdown(
        f"- หมวด: {CATEGORY_NAMES[question.category]}\n"
        f"- คุณตอบ equity {answer['equity']}% {side}ค่าจริง {abs(error):.1f} จุด"
        f" และมั่นใจ {answer['confidence']}%"
    )
    implied = "call" if answer["equity"] / 100 > question.break_even else "fold"
    if implied != answer["action"]:
        st.info(
            f"Equity {answer['equity']}% ที่คุณตอบ เทียบกับจุดคุ้มทุน"
            f" {question.break_even:.1%} แปลว่าควร{ACTIONS[implied]}"
            f" แต่คุณเลือก{chosen}"
        )
    show_solution(question)


def show_solution(question: Question) -> None:
    solution = explain(question)
    bet, total = question.bet, question.pot + 2 * question.bet
    st.markdown("#### วิธีคำนวณ")
    st.markdown(
        "**1. จุดคุ้มทุน**  \n"
        f"จ่าย {bet} เพื่อชิง {question.pot} + {bet} + {bet} = {total}"
        f" จุดคุ้มทุน = {bet} / {total} = **{question.break_even:.1%}**"
    )

    multiplier = 2 * solution.cards_to_come
    lines = [
        "**2. กะในใจ**  ",
        f"ตอนนี้คุณนำราว {solution.ahead}% ของช่วงไพ่คู่แข่ง"
        f" และตามอยู่ราว {100 - solution.ahead}%"
        f" เหลือไพ่อีก {solution.cards_to_come} ใบ จึงคิด out ละราว {multiplier}%\n",
    ]
    if solution.ahead < 100:
        listed = sum(len(text.split()) for text in solution.outs.values())
        for hand, text in solution.outs.items():
            lines.append(f"- ไพ่ที่ช่วยให้ได้{HAND_NAMES.get(hand, hand)}: {cards(text)}")
        lines.append(
            f"- ตอนตาม: นับ outs ได้ {listed} ใบ เฉลี่ยใช้ได้จริงราว"
            f" {solution.hero_outs} ใบ เพราะผลขึ้นกับมือที่เขาถือ"
            f" → equity ราว {solution.behind_equity}%"
        )
    if solution.ahead > 0:
        lines.append(
            f"- ตอนนำ: เขามีไพ่พลิกชนะเฉลี่ยราว {solution.villain_outs} ใบ"
            f" → equity ของคุณราว {solution.ahead_equity}%"
        )
    if 0 < solution.ahead < 100:
        lines.append(
            f"\nรวม: {solution.ahead}% × {solution.ahead_equity}%"
            f" + {100 - solution.ahead}% × {solution.behind_equity}%"
            f" ≈ **{solution.estimate}%**"
        )
    else:
        lines.append(f"\nรวม: equity ราว **{solution.estimate}%**")
    st.markdown("\n".join(lines))
    if solution.cards_to_come == 2 and max(solution.hero_outs, solution.villain_outs) > 8:
        st.caption("ถ้า outs เกิน 8 ใบ สูตร × 4 จะสูงเกินจริง จึงลบออก 1% ต่อใบที่เกิน")

    rows = "\n".join(
        f"| {GROUP_NAMES[group.name]} | {group.share:.0%} | {group.equity:.0%} |"
        for group in solution.groups
    )
    st.markdown(
        "**3. ค่าจริง (นับครบทุกกรณี)**\n\n"
        "| คู่แข่งถือ | สัดส่วน | equity ของคุณ |\n|---|---|---|\n"
        f"{rows}\n\n"
        f"ค่าเฉลี่ยถ่วงน้ำหนักตามสัดส่วน = **{question.equity:.1%}**"
    )
    if question.correct_action == "call":
        reason = "equity สูงกว่าจุดคุ้มทุน การตามจึงดีกว่าหมอบ"
    else:
        reason = "equity ต่ำกว่าจุดคุ้มทุน การหมอบจึงดีกว่าตาม"
    st.markdown(
        "**4. ตัดสินใจ**  \n"
        f"EV(call) = {question.equity:.3f} × {total} − {bet}"
        f" = {question.ev_call:+.1f} ส่วน EV(fold) = 0  \n{reason}"
    )


def show_stats() -> None:
    st.subheader("สถิติจากโหมดฝึก")
    answers = load_answers(DB, "practice")
    if not answers:
        st.info("ยังไม่มีคำตอบในโหมดฝึก")
        return
    summary = stats.summarise(answers)
    st.caption(f"จากคำตอบ {summary.n} ข้อ")
    if summary.n < 30:
        st.warning(
            f"มีแค่ {summary.n} ข้อ ตัวเลขยังแกว่งตามโชคมาก อย่าเพิ่งสรุปอะไรจากหน้านี้"
        )

    st.markdown("#### Equity ที่คุณกะ เทียบกับค่าจริง")
    bias, rmse = st.columns(2)
    bias.metric("Bias", f"{summary.bias * 100:+.1f} จุด")
    rmse.metric("RMSE", f"{summary.rmse * 100:.1f} จุด")
    st.caption(
        "Bias คือค่าเฉลี่ยของ (ที่คุณกะ − ค่าจริง) บวกแปลว่ากะสูงไป ลบแปลว่ากะต่ำไป"
        " ส่วน RMSE คือขนาดความคลาดเคลื่อนโดยทั่วไป โดยข้อที่พลาดมากมีน้ำหนักมากกว่า"
    )

    st.markdown("#### การตัดสินใจ")
    accuracy, lost = st.columns(2)
    accuracy.metric("ตัดสินใจถูก", f"{summary.accuracy:.0%}")
    lost.metric("EV ที่เสียเฉลี่ยต่อข้อ", f"{summary.ev_lost:.1%} ของ pot")
    st.caption(
        f"เส้นเทียบคือ {stats.CUE_ONLY_ACCURACY:.0%} เพราะแค่ดูขนาดเงินที่ลงกับประเภทคู่แข่ง"
        " โดยไม่ดูไพ่เลย ก็เดาถูกได้ราวนั้น ส่วน pot คือ pot ก่อนคู่แข่งลง"
    )

    st.markdown("#### Calibration: มั่นใจตรงกับความจริงไหม")
    st.metric("Brier score", f"{summary.brier:.3f}")
    st.caption(
        "Brier คือค่าเฉลี่ยของ (ความมั่นใจ − ผล)² โดยผลเป็น 1 ถ้าถูกและ 0 ถ้าผิด"
        f" ยิ่งต่ำยิ่งดี ถ้าตอบ 50% ทุกข้อจะได้ {stats.COIN_FLIP_BRIER}"
    )
    st.altair_chart(calibration_chart(stats.calibration(answers)))
    st.caption(
        "จุดต่ำกว่าเส้นประ = มั่นใจเกินจริง สูงกว่า = มั่นใจน้อยไป"
        " เส้นตั้งคือช่วงความน่าเชื่อถือ 95% ถ้ายังคร่อมเส้นประ แปลว่าข้อมูลยังบอกไม่ได้"
    )

    st.markdown("#### จุดอ่อนรายหมวด")
    weights = stats.practice_weights(answers)
    st.dataframe(
        pd.DataFrame(
            {
                "หมวด": CATEGORY_NAMES[name],
                "ถูก / ทั้งหมด": f"{p.correct} / {p.n}",
                "โอกาสตอบถูก": f"{p.mean:.0%}",
                "ช่วง 95%": f"{p.low:.0%} ถึง {p.high:.0%}",
                "โอกาสออกข้อต่อไป": f"{weights[name]:.0%}",
            }
            for name, p in sorted(
                stats.by_category(answers).items(), key=lambda item: item[1].mean
            )
        ),
        hide_index=True,
    )
    st.caption(
        "ใช้ Beta-Binomial: เริ่มจากถือว่าโอกาสตอบถูกเป็นเท่าไรก็ได้เท่าๆ กัน"
        " แล้วปรับตามจำนวนข้อที่ถูกและผิด หมวดที่มีข้อน้อยจึงอยู่ใกล้ 50% และช่วงกว้าง"
        " โหมดฝึกออกหมวดที่อ่อนบ่อยขึ้นตามคอลัมน์ขวาสุด"
    )
    st.info(
        "ใช้หน้านี้หาจุดอ่อน ไม่ใช่วัดว่าเก่งขึ้น เพราะโหมดฝึกเลือกหมวดที่อ่อนมาให้บ่อยกว่า"
        " ผลของโหมดทดสอบจะวิเคราะห์ใน Phase 5"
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
    return " ".join(
        f"{card[0].replace('T', '10')}{SUITS[card[1]]}" for card in text.split()
    )


main()
