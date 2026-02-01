#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VCP AI Analyzer - 멀티 AI 분석 (Gemini + GPT 동시 지원)
"""
import os
import logging
import time
import json
import asyncio
from typing import List, Dict, Optional
from concurrent.futures import ThreadPoolExecutor

from engine.config import app_config

logger = logging.getLogger(__name__)


class VCPMultiAIAnalyzer:
    """VCP 시그널 멀티 AI 분석기 (Gemini + GPT 동시 분석)"""

    def __init__(self):
        self.providers = app_config.VCP_AI_PROVIDERS
        self.gemini_client = None
        self.gpt_client = None
        
        logger.info(f"VCP MultiAI 분석기 초기화: {self.providers}")
        
        # Gemini 초기화
        if 'gemini' in self.providers:
            api_key = app_config.GOOGLE_API_KEY
            if api_key:
                try:
                    from google import genai
                    self.gemini_client = genai.Client(api_key=api_key)
                    logger.info("✅ Gemini 클라이언트 초기화 성공")
                except Exception as e:
                    logger.error(f"Gemini 초기화 실패: {e}")
            else:
                logger.warning("GOOGLE_API_KEY가 설정되지 않아 Gemini 사용 불가")
        
        # GPT (OpenAI) 초기화
        if 'gpt' in self.providers or 'openai' in self.providers:
            api_key = app_config.OPENAI_API_KEY
            if api_key:
                try:
                    from openai import OpenAI
                    self.gpt_client = OpenAI(api_key=api_key)
                    logger.info("✅ GPT (OpenAI) 클라이언트 초기화 성공")
                except Exception as e:
                    logger.error(f"GPT 초기화 실패: {e}")
            else:
                logger.warning("OPENAI_API_KEY가 설정되지 않아 GPT 사용 불가")
    
    def _build_vcp_prompt(self, stock_name: str, stock_data: Dict) -> str:
        """VCP 분석용 프롬프트 생성"""
        return f"""
당신은 주식 투자 전문가입니다. VCP(Volatility Contraction Pattern) 패턴 종목을 분석하세요.

[종목 정보]
- 종목명: {stock_name}
- 현재가: {stock_data.get('current_price', 'N/A')}
- VCP 점수: {stock_data.get('vcp_score', 'N/A')}
- 수축 비율: {stock_data.get('contraction_ratio', 'N/A')}
- 외국인 5일 순매수: {stock_data.get('foreign_5d', 'N/A')}주
- 기관 5일 순매수: {stock_data.get('inst_5d', 'N/A')}주

[분석 요청]
1. VCP 패턴과 수급 상황을 종합 분석
2. 매수/매도/관망 의견 제시
3. 신뢰도(0-100%) 평가

[출력 형식 - 반드시 JSON만 출력]
{{"action": "BUY|SELL|HOLD", "confidence": 75, "reason": "분석 요약 (한국어, 2-3문장)"}}
"""
    
    async def _analyze_with_gemini(self, stock_name: str, stock_data: Dict) -> Optional[Dict]:
        """Gemini로 분석"""
        if not self.gemini_client:
            return None
        
        try:
            prompt = self._build_vcp_prompt(stock_name, stock_data)
            model = app_config.VCP_GEMINI_MODEL
            
            start = time.time()
            
            # Gemini API 호출 (동기 호출을 executor로 실행)
            def _call():
                response = self.gemini_client.models.generate_content(
                    model=model,
                    contents=prompt
                )
                return response.text
            
            loop = asyncio.get_event_loop()
            with ThreadPoolExecutor() as executor:
                response_text = await loop.run_in_executor(executor, _call)
            
            elapsed = time.time() - start
            logger.debug(f"[Gemini] {stock_name} 분석 완료 ({elapsed:.2f}s)")
            
            # JSON 파싱
            result = self._parse_json_response(response_text)
            return result
            
        except Exception as e:
            logger.error(f"[Gemini] {stock_name} 분석 실패: {e}")
            return None
    
    async def _analyze_with_gpt(self, stock_name: str, stock_data: Dict) -> Optional[Dict]:
        """GPT로 분석"""
        if not self.gpt_client:
            return None
        
        try:
            prompt = self._build_vcp_prompt(stock_name, stock_data)
            model = app_config.VCP_GPT_MODEL
            
            start = time.time()
            
            # GPT API 호출 (동기 호출을 executor로 실행)
            def _call():
                response = self.gpt_client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": "당신은 주식 투자 전문가입니다. JSON 형식으로만 응답하세요."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    max_tokens=500
                )
                return response.choices[0].message.content
            
            loop = asyncio.get_event_loop()
            with ThreadPoolExecutor() as executor:
                response_text = await loop.run_in_executor(executor, _call)
            
            elapsed = time.time() - start
            logger.debug(f"[GPT] {stock_name} 분석 완료 ({elapsed:.2f}s)")
            
            # JSON 파싱
            result = self._parse_json_response(response_text)
            return result
            
        except Exception as e:
            logger.error(f"[GPT] {stock_name} 분석 실패: {e}")
            return None
    
    def _parse_json_response(self, text: str) -> Optional[Dict]:
        """LLM 응답에서 JSON 추출"""
        try:
            # 마크다운 코드 블록 제거
            text = text.strip()
            if text.startswith("```"):
                lines = text.split("\n")
                text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
            
            # JSON 파싱
            result = json.loads(text)
            
            # 필수 필드 검증
            if 'action' in result and 'confidence' in result:
                # action 정규화
                action = result['action'].upper()
                if action in ['BUY', 'SELL', 'HOLD']:
                    result['action'] = action
                else:
                    result['action'] = 'HOLD'
                return result
            
        except json.JSONDecodeError:
            # JSON 추출 시도
            import re
            match = re.search(r'\{[^}]+\}', text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except:
                    pass
        
        return None
    
    async def analyze_stock(self, stock_name: str, stock_data: Dict) -> Dict:
        """단일 종목 멀티 AI 분석 (Gemini + GPT 동시 실행)"""
        results = {
            'stock_name': stock_name,
            'gemini_recommendation': None,
            'gpt_recommendation': None
        }
        
        # 두 AI 동시 실행
        tasks = []
        
        if 'gemini' in self.providers:
            tasks.append(('gemini', self._analyze_with_gemini(stock_name, stock_data)))
        
        if 'gpt' in self.providers or 'openai' in self.providers:
            tasks.append(('gpt', self._analyze_with_gpt(stock_name, stock_data)))
        
        for provider, task in tasks:
            try:
                result = await task
                if result:
                    results[f'{provider}_recommendation'] = result
            except Exception as e:
                logger.error(f"[{provider}] 분석 오류: {e}")
        
        return results
    
    async def analyze_batch(self, stocks: List[Dict]) -> Dict[str, Dict]:
        """여러 종목 일괄 분석"""
        results = {}
        
        for stock in stocks:
            ticker = stock.get('ticker', '')
            name = stock.get('name', ticker)
            
            result = await self.analyze_stock(name, stock)
            results[ticker] = result
        
        return results
    
    def get_available_providers(self) -> List[str]:
        """현재 사용 가능한 AI 제공자 목록"""
        available = []
        if self.gemini_client:
            available.append('gemini')
        if self.gpt_client:
            available.append('gpt')
        return available


# 싱글톤 인스턴스
_vcp_analyzer = None

def get_vcp_analyzer() -> VCPMultiAIAnalyzer:
    """VCP Analyzer 싱글톤 인스턴스 반환"""
    global _vcp_analyzer
    if _vcp_analyzer is None:
        _vcp_analyzer = VCPMultiAIAnalyzer()
    return _vcp_analyzer
