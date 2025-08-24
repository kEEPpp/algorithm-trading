import time
import pyupbit
import datetime
import pandas as pd
import numpy as np
from typing import Optional, Dict, Any
import logging

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('trading_bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class UpbitAutoTrader:
    """업비트 자동매매 봇 클래스"""
    
    def __init__(self, access_key: str, secret_key: str, ticker: str = "KRW-BTC"):
        """
        초기화 함수
        
        Args:
            access_key: 업비트 API Access Key
            secret_key: 업비트 API Secret Key
            ticker: 거래할 암호화폐 티커 (기본값: KRW-BTC)
        """
        self.upbit = pyupbit.Upbit(access_key, secret_key)
        self.ticker = ticker
        self.min_order_amt = 5000  # 최소 주문 금액 (원)
        
    def get_balance(self, currency: str = "KRW") -> float:
        """잔고 조회"""
        try:
            balances = self.upbit.get_balances()
            for b in balances:
                if b['currency'] == currency:
                    if currency == "KRW":
                        return float(b['balance'])
                    else:
                        return float(b['balance']) + float(b['locked'])
            return 0
        except Exception as e:
            logger.error(f"잔고 조회 실패: {e}")
            return 0
    
    def get_current_price(self) -> Optional[float]:
        """현재가 조회"""
        try:
            return pyupbit.get_current_price(self.ticker)
        except Exception as e:
            logger.error(f"현재가 조회 실패: {e}")
            return None
    
    def get_moving_average(self, interval: str = "day", count: int = 20) -> Optional[float]:
        """이동평균선 조회"""
        try:
            df = pyupbit.get_ohlcv(self.ticker, interval=interval, count=count)
            return df['close'].rolling(window=count).mean().iloc[-1]
        except Exception as e:
            logger.error(f"이동평균선 조회 실패: {e}")
            return None
    
    def get_rsi(self, period: int = 14) -> Optional[float]:
        """RSI (Relative Strength Index) 계산"""
        try:
            df = pyupbit.get_ohlcv(self.ticker, interval="day", count=period * 2)
            df['change'] = df['close'].diff()
            
            gain = df['change'].clip(lower=0)
            loss = -df['change'].clip(upper=0)
            
            avg_gain = gain.rolling(window=period).mean()
            avg_loss = loss.rolling(window=period).mean()
            
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
            
            return rsi.iloc[-1]
        except Exception as e:
            logger.error(f"RSI 계산 실패: {e}")
            return None
    
    def get_bollinger_bands(self, period: int = 20, num_std: float = 2) -> Optional[Dict[str, float]]:
        """볼린저 밴드 계산"""
        try:
            df = pyupbit.get_ohlcv(self.ticker, interval="day", count=period)
            
            sma = df['close'].rolling(window=period).mean()
            std = df['close'].rolling(window=period).std()
            
            upper_band = sma + (std * num_std)
            lower_band = sma - (std * num_std)
            
            return {
                'upper': upper_band.iloc[-1],
                'middle': sma.iloc[-1],
                'lower': lower_band.iloc[-1]
            }
        except Exception as e:
            logger.error(f"볼린저 밴드 계산 실패: {e}")
            return None
    
    def buy_market_order(self, amount: float) -> Optional[Dict[str, Any]]:
        """시장가 매수"""
        try:
            if amount < self.min_order_amt:
                logger.warning(f"주문 금액이 최소 금액({self.min_order_amt}원) 미만입니다.")
                return None
            
            result = self.upbit.buy_market_order(self.ticker, amount)
            logger.info(f"매수 주문 실행: {result}")
            return result
        except Exception as e:
            logger.error(f"매수 주문 실패: {e}")
            return None
    
    def sell_market_order(self, volume: float) -> Optional[Dict[str, Any]]:
        """시장가 매도"""
        try:
            result = self.upbit.sell_market_order(self.ticker, volume)
            logger.info(f"매도 주문 실행: {result}")
            return result
        except Exception as e:
            logger.error(f"매도 주문 실패: {e}")
            return None
    
    def strategy_ma_cross(self) -> str:
        """이동평균선 교차 전략"""
        try:
            ma5 = self.get_moving_average("day", 5)
            ma20 = self.get_moving_average("day", 20)
            
            if ma5 is None or ma20 is None:
                return "HOLD"
            
            if ma5 > ma20 * 1.01:  # 골든크로스 (1% 이상 상승)
                return "BUY"
            elif ma5 < ma20 * 0.99:  # 데드크로스 (1% 이상 하락)
                return "SELL"
            else:
                return "HOLD"
        except Exception as e:
            logger.error(f"MA 크로스 전략 실행 실패: {e}")
            return "HOLD"
    
    def strategy_rsi(self) -> str:
        """RSI 전략"""
        try:
            rsi = self.get_rsi()
            
            if rsi is None:
                return "HOLD"
            
            if rsi < 30:  # 과매도
                return "BUY"
            elif rsi > 70:  # 과매수
                return "SELL"
            else:
                return "HOLD"
        except Exception as e:
            logger.error(f"RSI 전략 실행 실패: {e}")
            return "HOLD"
    
    def strategy_bollinger(self) -> str:
        """볼린저 밴드 전략"""
        try:
            bands = self.get_bollinger_bands()
            current_price = self.get_current_price()
            
            if bands is None or current_price is None:
                return "HOLD"
            
            if current_price < bands['lower']:  # 하단 밴드 돌파
                return "BUY"
            elif current_price > bands['upper']:  # 상단 밴드 돌파
                return "SELL"
            else:
                return "HOLD"
        except Exception as e:
            logger.error(f"볼린저 밴드 전략 실행 실패: {e}")
            return "HOLD"
    
    def combined_strategy(self) -> str:
        """복합 전략 (여러 지표 종합)"""
        strategies = [
            self.strategy_ma_cross(),
            self.strategy_rsi(),
            self.strategy_bollinger()
        ]
        
        buy_signals = strategies.count("BUY")
        sell_signals = strategies.count("SELL")
        
        # 2개 이상의 매수 신호
        if buy_signals >= 2:
            return "BUY"
        # 2개 이상의 매도 신호
        elif sell_signals >= 2:
            return "SELL"
        else:
            return "HOLD"
    
    def run(self, strategy: str = "combined", interval_minutes: int = 5):
        """
        자동매매 실행
        
        Args:
            strategy: 사용할 전략 ("ma_cross", "rsi", "bollinger", "combined")
            interval_minutes: 실행 간격 (분)
        """
        logger.info(f"자동매매 시작 - 전략: {strategy}, 간격: {interval_minutes}분")
        
        strategy_map = {
            "ma_cross": self.strategy_ma_cross,
            "rsi": self.strategy_rsi,
            "bollinger": self.strategy_bollinger,
            "combined": self.combined_strategy
        }
        
        if strategy not in strategy_map:
            logger.error(f"알 수 없는 전략: {strategy}")
            return
        
        strategy_func = strategy_map[strategy]
        
        while True:
            try:
                current_time = datetime.datetime.now()
                logger.info(f"===== {current_time} =====")
                
                # 현재 상태 확인
                krw_balance = self.get_balance("KRW")
                btc_balance = self.get_balance("BTC")
                current_price = self.get_current_price()
                
                if current_price is None:
                    logger.warning("현재가를 가져올 수 없습니다.")
                    time.sleep(60)
                    continue
                
                logger.info(f"KRW 잔고: {krw_balance:,.0f}원")
                logger.info(f"BTC 잔고: {btc_balance:.8f} BTC")
                logger.info(f"현재가: {current_price:,.0f}원")
                
                # 전략 실행
                signal = strategy_func()
                logger.info(f"신호: {signal}")
                
                # 매매 실행
                if signal == "BUY" and krw_balance > self.min_order_amt:
                    # 잔고의 90% 사용
                    buy_amount = krw_balance * 0.9
                    self.buy_market_order(buy_amount)
                    
                elif signal == "SELL" and btc_balance > 0.00008:  # 최소 거래 수량
                    self.sell_market_order(btc_balance)
                
                # 대기
                time.sleep(interval_minutes * 60)
                
            except KeyboardInterrupt:
                logger.info("자동매매 종료")
                break
            except Exception as e:
                logger.error(f"예상치 못한 오류: {e}")
                time.sleep(60)

def main():
    """메인 함수"""
    # API 키 설정 (실제 사용시 환경변수나 설정 파일에서 읽어오는 것을 권장)
    ACCESS_KEY = "Dt5qvKB4IRvdGbSxDCy8f3cwpxIVqyYTuwJ7GTqQ"
    SECRET_KEY = "9USYgI0Thx02kym9dAligS8l5uy0sWCM5OmuuxOM"
    
    # 자동매매 봇 생성
    trader = UpbitAutoTrader(ACCESS_KEY, SECRET_KEY, "KRW-BTC")
    
    # 자동매매 실행 (복합 전략, 5분 간격)
    trader.run(strategy="combined", interval_minutes=5)

if __name__ == "__main__":
    # 필수 라이브러리 설치 안내
    print("필수 라이브러리 설치:")
    print("pip install pyupbit pandas numpy")
    print("\n업비트 API 키 발급:")
    print("1. 업비트 로그인 후 마이페이지 → Open API 관리")
    print("2. 자산조회, 주문조회, 주문하기 권한 체크")
    print("3. Access Key와 Secret Key를 안전하게 보관")
    print("\n주의사항:")
    print("- 실제 거래 전 충분한 테스트를 진행하세요")
    print("- API 키는 절대 외부에 노출하지 마세요")
    print("- 손실 위험을 고려하여 투자하세요")
    
    # main() 함수를 호출하려면 아래 주석을 해제하세요
    # main()