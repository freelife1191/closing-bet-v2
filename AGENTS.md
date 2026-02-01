# PROJECT KNOWLEDGE BASE

**Generated:** 2026-02-01
**Type:** Korean Stock Market Analysis System (Python Flask + Next.js)

## OVERVIEW
AI-powered Korean stock market analysis system combining institutional flow analysis with VCP (Volatility Contraction Pattern) technical analysis. Uses Gemini 2.0 Flash and GPT via Z.ai for AI reasoning, Flask for backend API, and Next.js for dashboard UI.

## PROJECT STRUCTURE
```
./
├── engine/              # Core analysis engine (screening, scoring, AI analysis)
├── services/            # Background services (scheduler, notifier)
├── scripts/             # Utility scripts (data init, patching)
├── tests/               # pytest test suite
├── frontend/            # Next.js dashboard (TypeScript)
├── data/                # CSV/JSON data storage
├── logs/                # Application logs
├── flask_app.py         # Flask entry point (Blueprint-based)
├── run.py               # Interactive CLI menu
├── config.py            # Configuration (BacktestConfig, ScreenerConfig)
└── requirements.txt     # Python dependencies
```

## BUILD / LINT / TEST COMMANDS

### Python Backend
```bash
# Install dependencies
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run main application
python run.py                    # Interactive menu (1-6 options)
python flask_app.py              # Start Flask server (port 5001)

# Testing
pytest                          # Run all tests
pytest tests/                   # Run tests in directory
pytest tests/test_vcp.py        # Run specific test file
pytest tests/test_vcp.py::test_function  # Run specific test function
pytest -v                       # Verbose output
pytest --cov=engine             # With coverage report

# Update data
python scripts/init_data.py     # Initialize reference data
```

### Next.js Frontend
```bash
cd frontend

# Install dependencies
npm install

# Development
npm run dev                     # Start dev server (port 3000)

# Production
npm run build                   # Build for production
npm run start                   # Start production server
npm run lint                    # Run ESLint
```

## CODE STYLE GUIDELINES

### Python

**File Header:**
```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Brief module description
Detailed description if needed
"""
```

**Imports:** Organize in three groups (stdlib, third-party, local)
```python
import os
import sys
from typing import List, Dict, Optional
from dataclasses import dataclass, field

import pandas as pd
import numpy as np

from engine.config import app_config
from engine.models import StockData, Signal
```

**Naming Conventions:**
- Classes: `PascalCase` (e.g., `SmartMoneyScreener`)
- Functions/Variables: `snake_case` (e.g., `run_screening`, `market_gate`)
- Constants: `UPPER_SNAKE_CASE` (e.g., `KOSPI_TICKER`, `USD_KRW_TICKER`)
- Module-level constants: Place at top after imports

**Type Hints:**
```python
def analyze_stock(ticker: str, lookback_days: int = 60) -> Optional[Dict]:
    """Analyze stock returns dict or None."""
    ...

def generate_signals(self, results: pd.DataFrame) -> List[Signal]:
    """Return list of Signal objects."""
    ...
```

**Dataclasses:**
```python
from dataclasses import dataclass, field
from typing import List, Optional

@dataclass
class StockData:
    code: str
    name: str
    market: str
    sector: Optional[str] = None
    close: float = 0
    change_pct: float = 0

@dataclass
class Config:
    threshold: int = 50
    enabled: bool = True
    items: List[str] = field(default_factory=list)
```

**Enums:**
```python
from enum import Enum

class MarketRegime(Enum):
    KR_BULLISH = "강세장"
    KR_NEUTRAL = "중립"
    KR_BEARISH = "약세장"
```

**Logging:**
```python
import logging
logger = logging.getLogger(__name__)

logger.info("Operation started")
logger.warning("Warning message")
logger.error(f"Failed to process {ticker}: {error}")
```

**Error Handling:**
```python
try:
    result = process_data()
except Exception as e:
    logger.warning(f"Processing failed: {e}")
    continue  # or return None, raise, etc.
```

**Numeric Formatting:** Use underscores for readability
```python
initial_capital: float = 100_000_000  # 1억원
threshold: int = 5_000_000          # 500만주
```

**Async Pattern:** For LLM calls and I/O operations
```python
import asyncio

async def analyze_async(self, data: List[Dict]) -> Dict:
    """Async analysis method."""
    # Use await for async operations
    result = await self.llm_client.generate(data)
    return result

# Usage
result = asyncio.run(analyze_async(data))
```

### TypeScript / React

**File Header:**
```typescript
'use client';  // For client components

import { useState, useEffect } from 'react';
```

**Imports:** Organize by type
```typescript
// React/Next.js
import { useState, useRef, useEffect } from 'react';
import { usePathname } from 'next/navigation';

// External libraries
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

// Local components
import { Header } from './Header';
import { Modal } from './Modal';
```

**Interfaces:**
```typescript
interface Message {
  role: 'user' | 'model';
  parts: string[];
}

interface StockData {
  code: string;
  name: string;
  close: number;
  change_pct: number;
}
```

**Component Structure:**
```typescript
'use client';

import { useState, useEffect } from 'react';

export default function ComponentName() {
  const [state, setState] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);

  const handleClick = () => {
    // Handler logic
  };

  useEffect(() => {
    // Effect logic
  }, [dependency]);

  return (
    <div className="container">
      {/* JSX content */}
    </div>
  );
}
```

**Naming Conventions:**
- Components: `PascalCase` (e.g., `ChatWidget`, `StockChart`)
- Functions/Variables: `camelCase` (e.g., `handleSend`, `isLoading`)
- Constants: `UPPER_SNAKE_CASE` (e.g., `MAX_RETRIES`)
- Interfaces/Types: `PascalCase` (e.g., `Message`, `StockData`)

## WHERE TO LOOK

| Task | Location | Notes |
|------|----------|-------|
| Configuration | `config.py` | BacktestConfig, ScreenerConfig, MarketRegime, constants |
| Entry Points | `run.py`, `flask_app.py` | Interactive menu, Flask server (port 5001) |
| Core Engine | `engine/` | screener.py, models.py, llm_analyzer.py, market_gate.py |
| AI Integration | `engine/llm_analyzer.py`, `engine/kr_ai_analyzer.py` | Gemini 2.0 Flash, Z.ai (OpenAI-compatible) |
| Data Models | `engine/models.py` | StockData, Signal, ScoreDetail, dataclasses |
| Flask Routes | Check Blueprint imports in `flask_app.py` | API endpoints for frontend |
| Testing | `tests/` | pytest with pytest-asyncio, pytest-cov |
| Frontend | `frontend/src/` | Next.js app router, TypeScript components |
| Data Storage | `data/` | CSV/JSON files (prices, signals, analysis results) |

## ANTI-PATTERNS

- **Type suppression:** Never use `as any`, `@ts-ignore`, `@ts-expect-error` in TypeScript
- **Empty catch blocks:** Never use bare `except:` or `except Exception:` without logging
- **Deleting tests:** Never delete or modify failing tests to make them pass
- **Hardcoded paths:** Use `os.path` and `__file__` for cross-platform compatibility
- **Mixed patterns:** Follow existing consistent patterns - don't introduce new conventions

## UNIQUE STYLES

- **Dual AI Engine:** Gemini 2.0 Flash (deep reasoning) + Z.ai/GPT (fast batch processing)
- **Market Gate:** Top-level market condition check before individual stock analysis
- **Korean-English Mix:** Korean enum values with English code (`MarketRegime.KR_BULLISH`)
- **Dataclass-heavy configuration:** All config as typed dataclasses with defaults
- **Async LLM integration:** Non-blocking AI calls with async/await pattern
- **Vectorized calculations:** Pandas/numpy for performance-critical operations

## ENVIRONMENT VARIABLES (.env)

```bash
# Flask
FLASK_DEBUG=false
FLASK_PORT=5001
FLASK_HOST=0.0.0.0
LOG_LEVEL=INFO

# AI Models
GOOGLE_API_KEY=your_gemini_key
OPENAI_API_KEY=your_openai_key
GEMINI_MODEL=gemini-flash-latest
OPENAI_MODEL=gpt-4o
```

## NOTES

- **Port mapping:** Flask on 5001, Next.js dev on 3000
- **API Keys:** Required for AI functionality (Gemini or OpenAI/Z.ai)
- **Data updates:** Use `scripts/init_data.py` to initialize reference data
- **Logging:** Logs written to `logs/app.log`
- **Market data sources:** pykrx, finance-datareader, yfinance
- **Scheduler:** Background service in `services/scheduler.py` for automated updates
