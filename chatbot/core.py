#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KR Stock Chatbot Core - 메인 챗봇 클래스
Gemini AI 연동 및 대화 처리 로직 (지원 모델 설정 가능)
"""

import os
import logging
from typing import Optional, Callable, Dict, Any, List
from pathlib import Path
from datetime import datetime
import json

# Load .env file
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).parent.parent.parent / ".env"
    load_dotenv(env_path)
except ImportError:
    pass

try:
    from google import genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

from .prompts import build_system_prompt, get_welcome_message, SYSTEM_PERSONA

logger = logging.getLogger(__name__)

# 기본 설정 (env에서 오버라이드 가능)
DEFAULT_GEMINI_MODEL = "gemini-2.0-flash-lite"

# ... import lines ...

# 데이터 저장 경로 설정
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"

class MemoryManager:
    """간단한 인메모리 메모리 매니저 (JSON 파일 영구 저장)"""
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.file_path = DATA_DIR / "chatbot_memory.json"
        self.memories = self._load()
    
    def _load(self):
        if self.file_path.exists():
            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load memory: {e}")
        return {}

    def _save(self):
        try:
            if not DATA_DIR.exists():
                DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(self.memories, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Failed to save memory: {e}")

    def view(self):
        return self.memories
        
    def get(self, key):
        return self.memories.get(key)
        
    def add(self, key, value):
        self.memories[key] = {"value": value, "updated_at": datetime.now().isoformat()}
        self._save()
        return f"✅ 메모리 저장: {key} = {value}"
        
    def remove(self, key):
        if key in self.memories:
            del self.memories[key]
            self._save()
            return f"🗑️ 메모리 삭제: {key}"
        return "⚠️ 해당 키를 찾을 수 없습니다."
        
    def update(self, key, value):
        if key in self.memories:
            self.memories[key]["value"] = value
            self.memories[key]["updated_at"] = datetime.now().isoformat()
            self._save()
            return f"✅ 메모리 수정: {key} = {value}"
        return self.add(key, value)
        
    def clear(self):
        self.memories = {}
        self._save()
        return "🧹 메모리가 초기화되었습니다."
        
    def format_for_prompt(self):
        if not self.memories:
            return ""
        text = "## 사용자 정보 (Long-term Memory)\n"
        for k, v in self.memories.items():
            text += f"- **{k}**: {v['value']}\n"
        return text
        
    def to_dict(self):
        return self.memories

import uuid

class HistoryManager:
    """대화 히스토리 매니저 (세션별 관리 + JSON 영구 저장)"""
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.file_path = DATA_DIR / "chatbot_history.json"
        
        # Structure: { session_id: { id, title, messages, created_at, updated_at, model } }
        self.sessions = self._load()
        
    def _load(self):
        if self.file_path.exists():
            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    # Migration: if list (old format), convert to default session
                    if isinstance(data, list):
                        default_id = str(uuid.uuid4())
                        return {
                            default_id: {
                                "id": default_id,
                                "title": "이전 대화",
                                "messages": data,
                                "created_at": datetime.now().isoformat(),
                                "updated_at": datetime.now().isoformat(),
                                "model": "gemini-2.0-flash-lite"
                            }
                        }
                    return data
            except Exception as e:
                logger.error(f"Failed to load history: {e}")
        return {}

    def _save(self):
        try:
            if not DATA_DIR.exists():
                DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(self.sessions, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Failed to save history: {e}")

    def create_session(self, model_name: str = "gemini-2.0-flash-lite", save_immediate: bool = True) -> str:
        session_id = str(uuid.uuid4())
        self.sessions[session_id] = {
            "id": session_id,
            "title": "새로운 대화",
            "messages": [],
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "model": model_name
        }
        if save_immediate:
            self._save()
        return session_id

    def delete_session(self, session_id: str):
        if session_id in self.sessions:
            del self.sessions[session_id]
            self._save()
            return True
        return False

    def clear_all(self):
        self.sessions = {}
        self._save()

    def get_session(self, session_id: str):
        return self.sessions.get(session_id)

    def get_all_sessions(self):
        # Filter out empty or ephemeral-only sessions
        valid_sessions = []
        for s in self.sessions.values():
            msgs = s.get("messages", [])
            if not msgs:
                continue
            
            # Check if has any meaningful user message
            has_meaningful = False
            for m in msgs:
                if m["role"] == "user":
                    # Handle both string and object parts (legacy/new mix)
                    content = ""
                    parts = m.get("parts", [])
                    if parts:
                        p = parts[0]
                        if isinstance(p, dict):
                            content = p.get("text", "")
                        else:
                            content = str(p)
                    
                    # Ephemeral commands that shouldn't persist session
                    if not content.strip().startswith(("/status", "/help", "/memory view", "/clear")):
                        has_meaningful = True
                        break
            
            if has_meaningful:
                valid_sessions.append(s)

        # Sort by updated_at desc
        return sorted(
            valid_sessions, 
            key=lambda x: x.get("updated_at", ""), 
            reverse=True
        )

    def add_message(self, session_id: str, role: str, message: str, save: bool = True):
        if session_id not in self.sessions:
            # Fallback (Ephemeral check handled in chat, but here strictly requires existence or auto-create)
            # Since chat method handles ephemeral, if we reach here, we must modify a session.
            # If logic is correct, this might be rare, but let's be safe.
            self.create_session() # Auto-recover
            
        session = self.sessions[session_id]
        
        # FIX: Store parts as objects for Gemini SDK compatibility
        # parts=[{"text": "message"}] instead of parts=["message"]
        session["messages"].append({"role": role, "parts": [{"text": message}]})
        session["updated_at"] = datetime.now().isoformat()
        
        # Auto-title (first user message)
        if len(session["messages"]) == 1 and role == "user":
            clean_msg = message.strip().replace("\n", " ")
            session["title"] = clean_msg[:30] + "..." if len(clean_msg) > 30 else clean_msg
        elif len(session["messages"]) == 2 and role == "user": 
             clean_msg = message.strip().replace("\n", " ")
             session["title"] = clean_msg[:30] + "..." if len(clean_msg) > 30 else clean_msg

        # Limit per session (optional, kept 50 for now)
        if len(session["messages"]) > 50:
             session["messages"] = session["messages"][-50:]
             
        if save:
            self._save()

    def get_messages(self, session_id: str):
        session = self.sessions.get(session_id)
        if session:
            # FIX: Sanitize legacy messages where parts might be strings
            sanitized = []
            for msg in session["messages"]:
                new_parts = []
                for p in msg["parts"]:
                    if isinstance(p, str):
                        new_parts.append({"text": p})
                    else:
                        new_parts.append(p)
                sanitized.append({"role": msg["role"], "parts": new_parts})
            return sanitized
        return []

class KRStockChatbot:
    """
    VCP 기반 한국 주식 분석 챗봇
    """
    
    def __init__(
        self, 
        user_id: str,
        api_key: str = None,
        data_fetcher: Optional[Callable] = None
    ):
        self.user_id = user_id
        self.memory = MemoryManager(user_id)
        self.history = HistoryManager(user_id)
        self.data_fetcher = data_fetcher
        
        # .env에서 사용자 프로필 초기화 (기본값이 없을 때만 설정)
        self._init_user_profile_from_env()

        # Gemini 초기화
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY", "")
        self.available_models = []
        self.current_model_name = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
        self.client = None
        
        if GEMINI_AVAILABLE and self.api_key:
            try:
                self.client = genai.Client(api_key=self.api_key)
                self._init_models()
                logger.info(f"Gemini initialized for user: {user_id}")
            except Exception as e:
                logger.error(f"Gemini initialization failed: {e}")
        else:
            logger.warning("Gemini not available or API Config missing")
            
        # 데이터 캐시
        self._data_cache = None
        self._cache_timestamp = None
        self._cache_ttl = 60 # 60 seconds TTL

    def _init_user_profile_from_env(self):
        """환경변수에서 초기 사용자 프로필 설정"""
        profile = os.getenv("USER_PROFILE")
        if profile and not self.memory.memories: # 메모리가 비어있을 때만 초기화
            self.memory.add("user_profile", {"name": "흑기사", "persona": profile})
            logger.info("Initialized user profile from env")

    def get_user_profile(self) -> Dict[str, Any]:
        """사용자 프로필 조회"""
        profile = self.memory.get("user_profile")
        if profile and isinstance(profile, dict) and "value" in profile:
             # Legacy or wrapped format check
             val = profile["value"]
             if isinstance(val, dict): return val
             return {"name": "흑기사", "persona": str(val)}
        return {"name": "흑기사", "persona": "주식 투자를 배우고 있는 열정적인 투자자"}

    def update_user_profile(self, name: str, persona: str):
        """사용자 프로필 업데이트"""
        data = {"name": name, "persona": persona}
        self.memory.update("user_profile", data)
        return data

    def _init_models(self):
        """Available models setup from env"""
        env_models = os.getenv("CHATBOT_AVAILABLE_MODELS", "gemini-2.0-flash-lite,gemini-1.5-flash")
        model_names = [m.strip() for m in env_models.split(",") if m.strip()]
        
        if not model_names:
            model_names = [DEFAULT_GEMINI_MODEL]
            
        self.available_models = model_names
        
        if self.current_model_name not in self.available_models and self.available_models:
            self.current_model_name = self.available_models[0]

    def get_available_models(self) -> List[str]:
        return self.available_models

    def set_model(self, model_name: str):
        if model_name in self.available_models:
            self.current_model_name = model_name
            return True
        return False
        
    def _get_cached_data(self) -> Dict[str, Any]:
        """Fetch market data with caching"""
        now = datetime.now()
        if (self._data_cache is None or 
            self._cache_timestamp is None or
            (now - self._cache_timestamp).seconds > self._cache_ttl):
            
            try:
                if self.data_fetcher:
                    self._data_cache = self.data_fetcher()
                else:
                    self._data_cache = self._fetch_mock_data() # Use fallback/mock if no fetcher provided
                self._cache_timestamp = now
            except Exception as e:
                logger.error(f"Data fetch error: {e}")
                if self._data_cache is None:
                    self._data_cache = {"market": {}, "vcp_stocks": [], "sector_scores": {}}
        
        return self._data_cache

    def _fetch_mock_data(self):
         return {
             "market": {"kospi": "2600.00", "kosdaq": "850.00", "usd_krw": 1350, "market_gate": "YELLOW"},
             "vcp_stocks": [],
             "sector_scores": {}
         }

    def chat(self, user_message: str, model_name: str = None, files: List[Dict[str, Any]] = None, session_id: str = None) -> Dict[str, Any]:
        """
        메인 대화 함수
        Returns: { "response": str, "session_id": str }
        """
        target_model_name = model_name or self.current_model_name
        
        if not self.client:
             return {"response": "⚠️ AI 모델이 설정되지 않았거나 초기화에 실패했습니다.", "session_id": session_id}

        # Ephemeral check
        is_ephemeral = False
        if not files and user_message.strip().startswith(("/status", "/help", "/memory view")):
            is_ephemeral = True

        # 0. 세션 확인 및 생성
        # 세션이 없으면 새로 생성하되, Ephemeral 명령이면 바로 저장하지 않음 (Memory only)
        if not session_id or not self.history.get_session(session_id):
            session_id = self.history.create_session(model_name=target_model_name, save_immediate=not is_ephemeral)

        # 1. 명령어 체크 (파일이 없을 때만)
        if not files and user_message.startswith("/"):
            try:
                cmd_resp = self._handle_command(user_message, session_id)
                
                # Ephemeral 명령이어도 메모리에는 남겨야 함 (화면 표시용)
                # 단, save=False로 디스크 저장은 건너뜀
                should_save = not is_ephemeral
                
                # User Message 기록
                self.history.add_message(session_id, "user", user_message, save=should_save)
                
                # Model Response 기록
                self.history.add_message(session_id, "model", cmd_resp, save=should_save)
                
                return {"response": cmd_resp, "session_id": session_id}
            except Exception as e:
                logger.error(f"Command error: {e}")
                return {"response": f"⚠️ 명령어 처리 중 오류가 발생했습니다: {str(e)}", "session_id": session_id}
            
        # 2. 시장 데이터 가져오기 (챗봇 컨텍스트용)
        data = self._get_cached_data()
        market_data = data.get("market", {})
        vcp_data = data.get("vcp_stocks", [])
        sector_scores = data.get("sector_scores", {})

        # 3. 특정 종목 질문인지 확인 (텍스트 기반)
        stock_context = self._detect_stock_query(user_message)

        # 4. 시스템 프롬프트 구성
        system_prompt = build_system_prompt(
            memory_text=self.memory.format_for_prompt(),
            market_data=market_data,
            vcp_data=vcp_data,
            sector_scores=sector_scores,
            current_model=target_model_name
        )
        
        if stock_context:
            system_prompt += f"\n\n## 질문 대상 종목 상세\n{stock_context}"
        
        # 5. Gemini 호출
        try:
            # 채팅 히스토리 로드
            chat_history = self.history.get_messages(session_id)
            
            # 멀티모달 프롬프트 구성
            content_parts = []
            
            if files:
                for file in files:
                    content_parts.append({
                        "mime_type": file["mime_type"],
                        "data": file["data"]
                    })
            
            full_user_content = f"{system_prompt}\n\n[사용자 메시지]: {user_message}"
            content_parts.append(full_user_content)

            chat_session = self.client.chats.create(
                model=target_model_name,
                history=chat_history
            )
            
            response = chat_session.send_message(content_parts)
            bot_response = response.text
            
            # 6. 히스토리 저장
            user_history_msg = user_message
            if files:
                user_history_msg += f" [파일 {len(files)}개 첨부됨]"
                
            self.history.add_message(session_id, "user", user_history_msg)
            self.history.add_message(session_id, "model", bot_response)
            
            return {"response": bot_response, "session_id": session_id}
            
        except Exception as e:
            logger.error(f"Chat error: {e}")
            return {"response": f"⚠️ 오류가 발생했습니다: {str(e)}", "session_id": session_id}

    def _fallback_response(self, user_message: str, vcp_data: list) -> str:
        """AI 사용 불가 시 폴백 응답"""
        lower_msg = user_message.lower()
        if any(kw in lower_msg for kw in ['뭐 살', '추천', '종목', 'top']):
            if vcp_data:
                response = "📊 **오늘의 수급 상위 종목**\n\n"
                for i, stock in enumerate(vcp_data[:5], 1):
                    name = stock.get('name', 'N/A')
                    score = stock.get('supply_demand_score', 0)
                    response += f"{i}. **{name}**: {score}점\n"
                return response
            return "현재 데이터를 불러올 수 없습니다."
        return "질문을 이해하지 못했습니다."

    def _detect_stock_query(self, message: str) -> Optional[str]:
        """종목 관련 질문 감지 및 상세 정보 반환"""
        data = self._get_cached_data()
        vcp_stocks = data.get("vcp_stocks", [])
        
        # Explicit context provided by frontend (e.g. "[삼성전자(005930)] 전망")
        # Or simple scan
        for stock in vcp_stocks:
            name = stock.get('name', '')
            ticker = stock.get('ticker', '')
            
            if name and (name in message or ticker in message):
                return self._format_stock_info(stock)
        return None

    def _format_stock_info(self, stock: Dict) -> str:
        """종목 정보 포맷팅"""
        name = stock.get('name', 'N/A')
        ticker = stock.get('ticker', '')
        score = stock.get('supply_demand_score', 0)
        stage = stock.get('supply_demand_stage', '')
        double = "✅ 쌍끌이" if stock.get('is_double_buy') else ""
        
        foreign_5d = stock.get('foreign_5d', 0)
        inst_5d = stock.get('inst_5d', 0)
        
        return f"""**{name}** ({ticker})
- 수급 점수: {score}점 ({stage})
- 외국인 5일: {foreign_5d}주
- 기관 5일: {inst_5d}주
{double}"""

    def _handle_command(self, command: str, session_id: str = None) -> str:
        """명령어 처리"""
        parts = command.split(maxsplit=3)
        cmd = parts[0].lower()
        
        if cmd == "/memory":
            return self._handle_memory_command(parts[1:])
        
        elif cmd == "/clear":
            if len(parts) > 1 and parts[1] == "all":
                self.history.clear_all()
                self.memory.clear()
                return "✅ 모든 데이터가 초기화되었습니다."
            else:
                if session_id:
                     # Clear messages in current session
                     session = self.history.get_session(session_id)
                     if session:
                         session["messages"] = []
                         self.history._save()
                         return "🧹 현재 대화 세션이 초기화되었습니다."
                return "⚠️ 세션 ID가 없어 초기화할 수 없습니다."
        
        elif cmd == "/status":
            return self._get_status_message()
        
        elif cmd == "/help":
            return self._get_help()
        
        elif cmd == "/refresh":
            self._data_cache = None
            return "✅ 데이터 캐시가 새로고침되었습니다."

        elif cmd == "/model":
            if len(parts) > 1:
                if self.set_model(parts[1]):
                    # Update session model too if we want persistence preference
                    if session_id:
                        sess = self.history.get_session(session_id)
                        if sess:
                             sess["model"] = parts[1]
                             self.history._save()
                    return f"✅ 모델이 '{parts[1]}'로 변경되었습니다."
                return f"⚠️ 유효하지 않은 모델입니다. 가능한 모델: {', '.join(self.get_available_models())}"
            else:
                available_models = '\n'.join([f"- {m}" for m in self.get_available_models()])
                return f"""🤖 **모델 설정**
━━━━━━━━━━━━━━━━━━━━

📌 **현재 모델**: {self.current_model_name}

📋 **사용 가능 모델**:
{available_models}

━━━━━━━━━━━━━━━━━━━━"""
        
        else:
            return f"❓ 알 수 없는 명령어: {cmd}\n/help로 명령어를 확인하세요."
    
    def _handle_memory_command(self, args: list) -> str:
        """메모리 명령어 처리"""
        if not args:
            args = ["view"]
        
        action = args[0].lower()
        
        if action == "view":
            memories = self.memory.view()
            if not memories:
                return "📭 저장된 메모리가 없습니다."
            
            result = "📝 **저장된 메모리**\n"
            for i, (key, data) in enumerate(memories.items(), 1):
                result += f"{i}. **{key}**: {data['value']}\n"
            return result
        
        elif action == "add" and len(args) >= 3:
            key = args[1]
            value = " ".join(args[2:])
            return self.memory.add(key, value)
        
        elif action == "remove" and len(args) >= 2:
            return self.memory.remove(args[1])
        
        elif action == "update" and len(args) >= 3:
            key = args[1]
            value = " ".join(args[2:])
            return self.memory.update(key, value)
        
        elif action == "clear":
            return self.memory.clear()
        
        else:
            return """**사용법:**
`/memory view` - 저장된 메모리 보기
`/memory add 키 값` - 메모리 추가
`/memory update 키 값` - 메모리 수정  
`/memory remove 키` - 메모리 삭제
`/memory clear` - 전체 삭제"""
    
    def _get_status_message(self) -> str:
        """현재 상태 확인 메시지"""
        status = self.get_status()
        return f"""📊 **현재 상태**
━━━━━━━━━━━━━━━━━━━━

- 👤 **사용자**: {status['user_id']}
- 🖥️ **모델**: {status['model']}
- 💾 **저장된 메모리**: {status['memory_count']}개
- 💬 **대화 히스토리**: {status['history_count']}개

━━━━━━━━━━━━━━━━━━━━"""
    
    def _get_help(self) -> str:
        """도움말"""
        return """🤖 **스마트머니봇 도움말**

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📌 **일반 대화**

그냥 질문하면 됩니다!

* "오늘 뭐 살까?"
* "삼성전자 어때?"
* "반도체 섹터 상황은?"

📌 **명령어**

* `/memory view` - 저장된 정보 보기
* `/memory add 키 값` - 정보 저장
* `/memory remove 키` - 정보 삭제
* `/clear` - 대화 히스토리 초기화
* `/clear all` - 모든 데이터 초기화
* `/status` - 현재 상태 확인
* `/refresh` - 데이터 새로고침
* `/help` - 도움말

📌 **저장 추천 정보**

* 투자성향: 공격적/보수적/중립
* 관심섹터: 반도체, 2차전지 등
* 보유종목: 삼성전자, SK하이닉스 등

━━━━━━━━━━━━━━━━━━━━━━━━━━━━"""

    def get_welcome_message(self) -> str:
        """웰컴 메시지 반환 (VCP 데이터 기반)"""
        # Fetch current data to make welcome message dynamic
        data = self._get_cached_data()
        vcp_data = data.get("vcp_stocks", [])
        return get_welcome_message(vcp_data)

    def get_memory(self):
        return self.memory.to_dict()
        
    def update_memory(self, data):
        for k, v in data.items():
            self.memory.add(k, v)
            
    def clear_memory(self):
        self.memory.clear()
        
    def get_history(self):
        return self.history.to_dict()
    
    def clear_history(self):
        self.history.clear()
        
    def get_status(self):
        return {
            "user_id": self.user_id,
            "model": self.current_model_name,
            "available_models": self.get_available_models(),
            "memory_count": len(self.memory.view()),
            "history_count": len(self.history.get_all_sessions())
        }
