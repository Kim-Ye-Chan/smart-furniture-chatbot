import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import json

# ==========================================
# 0. 데이터 로드 (캐싱하여 속도 최적화)
# ==========================================
@st.cache_data
def load_data():
    steps_df = pd.read_csv('steps_hourly.csv')
    sleep_df = pd.read_csv('sleep_daily.csv')
    
    # 동적 날짜 추출 로직
    today_date = steps_df['date'].max()
    today_dt = datetime.strptime(today_date, '%Y-%m-%d')
    past_7_days = [(today_dt - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(7, 0, -1)]
    target_hour_str = '14:00'
    
    return steps_df, sleep_df, today_date, past_7_days, target_hour_str

steps_df, sleep_df, today_date, past_7_days, target_hour_str = load_data()

# ==========================================
# 1. 데이터 처리 코어 로직 (앞서 만든 함수들)
# ==========================================
def get_cumulative_steps(df, target_date, target_hour):
    subset = df[(df['date'] == target_date) & (df['hour'] < target_hour)]
    return subset['steps'].sum()

def get_past_7_days_steps_info(df, date_list, target_hour):
    filtered_df = df[(df['date'].isin(date_list)) & (df['hour'] < target_hour)]
    daily_steps = filtered_df.groupby('date')['steps'].sum().to_dict()
    median_steps = int(pd.Series(daily_steps).median())
    return daily_steps, median_steps

def get_sleep_time(df, target_date):
    row = df[df['date'] == target_date]
    if not row.empty:
        return row['total_sleep_minutes'].values[0]
    return 0

def get_past_7_days_sleep_median(df, date_list):
    filtered_df = df[df['date'].isin(date_list)]
    return int(filtered_df['total_sleep_minutes'].median())

def get_furniture_recommendation(today_steps, median_steps, today_sleep_minutes):
    activity_status = "LOW_ACTIVITY" if today_steps < (median_steps * 0.7) else "NORMAL_ACTIVITY"
    sleep_status = "SHORT_SLEEP" if today_sleep_minutes < 360 else "ENOUGH_SLEEP"
    
    selected_actions = []
    reason = ""
    if sleep_status == "SHORT_SLEEP":
        selected_actions = ["CHAIR_RELAX", "LIGHT_WARM"]
        reason = "오늘 수면시간이 짧아 휴식을 지원하는 가구 동작을 우선했습니다."
    elif sleep_status == "ENOUGH_SLEEP" and activity_status == "LOW_ACTIVITY":
        selected_actions = ["DESK_STAND"]
        reason = "충분한 수면을 취했지만 활동량이 낮아, 스탠딩 데스크 모드를 통해 활동을 권장합니다."
    elif sleep_status == "ENOUGH_SLEEP" and activity_status == "NORMAL_ACTIVITY":
        selected_actions = []
        reason = "오늘 수면과 활동량이 모두 양호하여 별도의 가구 조정을 진행하지 않습니다."
        
    result = {
        "activity_status": activity_status,
        "sleep_status": sleep_status,
        "selected_actions": selected_actions,
        "reason": reason
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


# ==========================================
# 2. 유연한 규칙 기반 질문 라우터 (Router)
# ==========================================
def process_question(user_input):
    """사용자의 입력을 분석하여 적절한 함수를 실행하고 답변 문자열을 반환합니다."""
    text = user_input.replace(" ", "") # 띄어쓰기 무시하고 키워드 검사
    
    # [질문 1] 오늘 누적 걸음 수
    if "오늘" in text and "걸음" in text and "추천" not in text:
        steps = get_cumulative_steps(steps_df, today_date, target_hour_str)
        return f"{today_date} {target_hour_str}까지의 누적 걸음 수는 총 {steps}보입니다."
        
    # [질문 2] 과거 7일 각각의 걸음 수
    elif "7일" in text and "걸음" in text and ("각각" in text or "알려줘" in text):
        daily_steps_dict, _ = get_past_7_days_steps_info(steps_df, past_7_days, target_hour_str)
        ans = ""
        for date, steps in daily_steps_dict.items():
            ans += f"- **{date}**: {steps}보\n"  # 리스트 형태로 예쁘게 출력
        return ans
        
    # [질문 3] 과거 7일 걸음 수 중앙값
    elif "7일" in text and "걸음" in text and "중앙값" in text:
        _, steps_median = get_past_7_days_steps_info(steps_df, past_7_days, target_hour_str)
        start_date, end_date = past_7_days[0], past_7_days[-1]
        return f"비교 기간: {start_date}부터 {end_date}\n\n각 날짜의 {target_hour_str}까지 누적 걸음 수를 기준으로 계산한 결과입니다.\n\n과거 7일 누적 걸음 수 중앙값은 **{steps_median}보**입니다."

    # [질문 4] 오늘 수면시간
    elif "수면시간" in text and ("오늘" in text or "2026-08-10" in text):
        sleep_min = get_sleep_time(sleep_df, today_date)
        h, m = divmod(sleep_min, 60)
        return f"{today_date}의 총 수면시간은 {sleep_min}분이며, 약 {h}시간 {m}분입니다."
        
    # [질문 5] 과거 7일 수면시간 중앙값
    elif "7일" in text and "수면" in text and "중앙값" in text:
        sleep_median = get_past_7_days_sleep_median(sleep_df, past_7_days)
        h, m = divmod(sleep_median, 60)
        start_date, end_date = past_7_days[0], past_7_days[-1]
        return f"비교 기간: {start_date}부터 {end_date}\n\n과거 7일 수면시간 중앙값은 **{sleep_median}분**이며, 약 {h}시간 {m}분입니다."
        
    # [질문 6] 가구 추천
    elif "추천" in text and "가구" in text:
        today_steps = get_cumulative_steps(steps_df, today_date, target_hour_str)
        _, steps_median = get_past_7_days_steps_info(steps_df, past_7_days, target_hour_str)
        today_sleep_min = get_sleep_time(sleep_df, today_date)
        
        result_json = get_furniture_recommendation(today_steps, steps_median, today_sleep_min)
        return f"현재 상태에 기반한 가구 추천 결과입니다:\n```json\n{result_json}\n```"
        
    # [예외 처리] 지원하지 않는 질문
    else:
        return (
            "죄송합니다. 지원하지 않는 질문입니다. 아래의 질문들을 입력해 보세요.\n"
            "- 2026-08-10 14:00까지 오늘 몇 걸음 걸었어?\n"
            "- 과거 7일 각각의 14:00까지 누적 걸음 수를 알려줘.\n"
            "- 과거 7일의 14:00 누적 걸음 수 중앙값은 얼마야?\n"
            "- 2026-08-10의 총 수면시간은 얼마야?\n"
            "- 과거 7일 수면시간 중앙값은 얼마야?\n"
            "- 오늘 컨디션에 맞게 가구를 추천해 줘."
        )


# ==========================================
# 3. Streamlit UI (웹 화면 구성)
# ==========================================
st.set_page_config(page_title="스마트가구 챗봇", layout="wide")
st.title("🛏️ 스마트가구 챗봇 (수면 & 활동 분석)")

# 지원 질문 목록 (처음 로드 시 표시)
with st.sidebar:
    st.markdown("### 지원 가능한 질문 목록")
    st.info(
        "1. 2026-08-10 14:00까지 오늘 몇 걸음 걸었어?\n"
        "2. 과거 7일 각각의 14:00까지 누적 걸음 수를 알려줘.\n"
        "3. 과거 7일의 14:00 누적 걸음 수 중앙값은 얼마야?\n"
        "4. 2026-08-10의 총 수면시간은 얼마야?\n"
        "5. 과거 7일 수면시간 중앙값은 얼마야?\n"
        "6. 오늘 컨디션에 맞게 가구를 추천해 줘."
    )

# 세션 상태 초기화 (대화 기록 저장)
if "messages" not in st.session_state:
    st.session_state.messages = []

# 이전 대화 기록 화면에 출력
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# 사용자 입력 처리
if prompt := st.chat_input("질문을 입력하세요..."):
    # 사용자 메시지 화면에 표시 및 저장
    with st.chat_message("user"):
        st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    # 챗봇 응답 생성 및 화면에 표시
    response = process_question(prompt)
    with st.chat_message("assistant"):
        st.markdown(response)
    st.session_state.messages.append({"role": "assistant", "content": response})