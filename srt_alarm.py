"""
SRT 기차표 매진 모니터링 + 자동 예약 프로그램
필요 라이브러리: pip install git+https://github.com/ryanking13/SRT.git requests
실행 방법: caffeinate -i python3 srt_alarm.py
"""

import time
import sys
import requests
from datetime import datetime
from SRT import SRT, SRTLoginError, SRTResponseError
from SRT.netfunnel import NetFunnelHelper

# NetFunnel _set_complete 에러 무시 패치
def _set_complete_patch(self, key: str):
    try:
        params = {
            "opcode": self.OP_CODE["setComplete"],
            "key": key,
            "nfid": "0",
            "prefix": f"NetFunnel.gRtype={self.OP_CODE['setComplete']};",
            "js": "true",
            self._get_timestamp_for_netfunnel(): "",
        }
        self.session.get(self.NETFUNNEL_URL, params=params)
    except Exception:
        pass

NetFunnelHelper._set_complete = _set_complete_patch

# ──────────────────────────────────────────────
# ✅ 여기만 수정하세요
# ──────────────────────────────────────────────
MEMBER_ID        = "회원번호입력"      # SRT 로그인 회원번호
PASSWORD         = "비밀번호입력"      # SRT 비밀번호

DEP_STATION      = "수서"            # 출발역
ARR_STATION      = "울산(통도사)"     # 도착역
DATE             = "20260511"        # 날짜 (YYYYMMDD)
TIME             = "070500"          # 출발 시각 이후 (HHMMSS)

TARGET_TRAIN_NO  = "309"             # 예약할 열차번호 (SRT309 → "309"), 상관없으면 None
TRAIN_COUNT      = 5                 # 조회할 열차 수
CHECK_EVERY      = 120               # 확인 주기(초) - 너무 짧으면 IP 차단 위험

TELEGRAM_TOKEN   = "봇토큰"          # @BotFather에서 발급
TELEGRAM_CHAT_ID = "채팅ID"          # @userinfobot에서 확인
# ──────────────────────────────────────────────


def send_alert(message):
    print(f"\n🔔 {message}\n" + "=" * 50)
    try:
        requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": f"🚄 {message}"},
            timeout=10,
        )
    except Exception as e:
        print(f"⚠️ 텔레그램 전송 실패: {e}")


def main():
    print("=" * 50)
    print(f"🚄 SRT 모니터링 시작: {DEP_STATION}→{ARR_STATION} / {DATE} / {TIME[:2]}:{TIME[2:4]} 이후")
    if TARGET_TRAIN_NO:
        print(f"   대상 열차: SRT{TARGET_TRAIN_NO}")
    print(f"   확인 주기: {CHECK_EVERY}초  |  종료: Ctrl+C")
    print("=" * 50)

    try:
        srt = SRT(MEMBER_ID, PASSWORD)
    except SRTLoginError as e:
        print(f"❌ 로그인 실패: {e}")
        return

    attempt = 0
    while True:
        attempt += 1
        now = datetime.now().strftime("%H:%M:%S")
        print(f"[{now}] #{attempt} 확인 중...", end=" ", flush=True)

        try:
            trains = srt.search_train(
                dep=DEP_STATION, arr=ARR_STATION,
                date=DATE, time=TIME,
                available_only=False,
            )
        except Exception as e:
            print(f"⚠️  조회 오류: {e}")
            time.sleep(CHECK_EVERY)
            continue

        reserved = False
        target_found = False
        for train in trains[:TRAIN_COUNT]:
            if TARGET_TRAIN_NO and train.train_number != TARGET_TRAIN_NO:
                continue
            target_found = True
            if not (train.general_seat_available() or train.special_seat_available()):
                print(f"SRT{train.train_number} 매진")
                break

            try:
                reservation = srt.reserve(train)
                reserved = True
                h, m = train.dep_time[0:2], train.dep_time[2:4]
                dl_d = reservation.payment_date
                dl_t = reservation.payment_time
                msg = (
                    f"{DEP_STATION}→{ARR_STATION} {h}:{m} 출발 (SRT{train.train_number}) 예약 완료!\n"
                    f"예약번호: {reservation.reservation_number}\n"
                    f"결제기한: {dl_d[4:6]}/{dl_d[6:8]} {dl_t[0:2]}:{dl_t[2:4]}\n"
                    f"⚠️ 앱에서 결제하세요!"
                )
                send_alert(msg)
                break
            except Exception as e:
                print(f"⚠️  예약 실패: {e}")

        if not target_found:
            print("열차 미조회")

        if reserved:
            print("예약 완료 — 모니터링 종료")
            break
        else:
            time.sleep(CHECK_EVERY)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n모니터링 종료.")
