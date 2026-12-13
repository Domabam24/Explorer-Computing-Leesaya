import streamlit as st
import pandas as pd

st.set_page_config(page_title="모임 정산 도우미", page_icon="💸", layout="centered")

st.title("💸 모임 정산 도우미")
st.caption("여러 사람이 돌아가며 결제한 모임 비용을, 송금 횟수가 가장 적게 정산해 줍니다.")

# ---------------- 1. 참여자 입력 ----------------
st.header("1. 참여자")
names_text = st.text_input("참여자 이름을 쉼표(,)로 구분해 입력하세요", "민수, 지영, 현우, 사야")
people = [n.strip() for n in names_text.split(",") if n.strip()]
people = list(dict.fromkeys(people))  # 중복 제거, 순서 유지

if len(people) < 2:
    st.warning("참여자를 2명 이상 입력해 주세요.")
    st.stop()

# ---------------- 2. 지출 내역 입력 ----------------
st.header("2. 지출 내역")
st.write("표에 직접 행을 추가·수정할 수 있어요. 각 지출은 참여자 전원이 똑같이 나눠 냅니다.")

if "expenses" not in st.session_state:
    st.session_state.expenses = pd.DataFrame(
        {
            "항목": ["저녁 식사", "카페", "노래방"],
            "결제자": [people[0], people[1 % len(people)], people[2 % len(people)]],
            "금액": [84000, 23000, 30000],
        }
    )

df = st.data_editor(
    st.session_state.expenses,
    num_rows="dynamic",
    use_container_width=True,
    column_config={
        "항목": st.column_config.TextColumn("항목"),
        "결제자": st.column_config.SelectboxColumn("결제자", options=people, required=True),
        "금액": st.column_config.NumberColumn("금액(원)", min_value=0, step=100, format="%d"),
    },
    key="editor",
)

df = df.dropna(subset=["결제자", "금액"])
df = df[df["결제자"].isin(people)]
df["금액"] = df["금액"].astype(int)

unit = st.radio("송금액 반올림 단위", [1, 10, 100, 1000], index=2, horizontal=True,
                format_func=lambda u: f"{u}원")

total = int(df["금액"].sum())
if total == 0:
    st.info("지출 금액을 입력하면 정산 결과가 나타납니다.")
    st.stop()

# ---------------- 3. 계산 ----------------
share = total / len(people)
paid = df.groupby("결제자")["금액"].sum().reindex(people, fill_value=0)
balance = paid - share  # +면 받을 돈, -면 낼 돈

summary = pd.DataFrame({
    "낸 돈": paid.astype(int),
    "부담할 돈": [round(share)] * len(people),
    "차액(+받을 돈 / -낼 돈)": balance.round().astype(int),
})


def settle(bal: pd.Series, unit: int):
    """받을 사람과 낼 사람을 금액이 큰 순서대로 짝지어 송금 횟수를 줄이는 탐욕 알고리즘"""
    creditors = [[p, v] for p, v in bal.items() if v > 0.5]
    debtors = [[p, -v] for p, v in bal.items() if v < -0.5]
    creditors.sort(key=lambda x: -x[1])
    debtors.sort(key=lambda x: -x[1])
    transfers = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        amount = min(debtors[i][1], creditors[j][1])
        rounded = int(round(amount / unit) * unit)
        if rounded > 0:
            transfers.append((debtors[i][0], creditors[j][0], rounded))
        debtors[i][1] -= amount
        creditors[j][1] -= amount
        if debtors[i][1] < 0.5:
            i += 1
        if creditors[j][1] < 0.5:
            j += 1
    return transfers


transfers = settle(balance, unit)

# ---------------- 4. 결과 ----------------
st.header("3. 정산 결과")
c1, c2, c3 = st.columns(3)
c1.metric("총 지출", f"{total:,}원")
c2.metric("1인당", f"{round(share):,}원")
c3.metric("필요한 송금", f"{len(transfers)}번")

st.subheader("누가 얼마를 냈나")
st.bar_chart(summary[["낸 돈", "부담할 돈"]])
st.dataframe(summary, use_container_width=True)

st.subheader("💌 송금 안내")
if transfers:
    for sender, receiver, amount in transfers:
        st.success(f"**{sender}** → **{receiver}** : {amount:,}원")
else:
    st.success("이미 모두 똑같이 냈어요! 송금할 필요가 없습니다.")

# 단톡방에 붙여넣을 메시지
msg_lines = [f"[모임 정산] 총 {total:,}원 / 1인당 {round(share):,}원"]
msg_lines += [f"- {s} → {r}: {a:,}원" for s, r, a in transfers] or ["- 송금할 필요 없음"]
st.subheader("📋 단톡방용 메시지")
st.code("\n".join(msg_lines), language=None)

st.caption("※ 반올림 때문에 실제 금액과 몇 원~몇백 원 차이가 날 수 있습니다.")
