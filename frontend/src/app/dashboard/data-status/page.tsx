'use client';

import { useEffect, useState, useCallback, useRef } from 'react';
import Modal from '@/app/components/Modal';

// Tooltip 컴포넌트
function Tooltip({ children, content, className = "", position = "top", align = "center", wide = false }: {
  children: React.ReactNode,
  content: string,
  className?: string,
  position?: 'top' | 'bottom',
  align?: 'left' | 'center' | 'right',
  wide?: boolean
}) {
  const positionClass = position === 'bottom' ? 'top-full mt-2' : 'bottom-full mb-2';
  const arrowClass = position === 'bottom' ? 'bottom-full border-b-gray-900/95 -mb-1' : 'top-full border-t-gray-900/95 -mt-1';
  const widthClass = wide ? 'w-64 max-w-[280px]' : 'w-52 max-w-[220px]';

  let alignClass = 'left-1/2 -translate-x-1/2';
  let arrowAlignClass = 'left-1/2 -translate-x-1/2';

  if (align === 'left') {
    alignClass = 'left-0';
    arrowAlignClass = 'left-4';
  } else if (align === 'right') {
    alignClass = 'right-0';
    arrowAlignClass = 'right-4';
  }

  return (
    <span className={`relative group/tooltip inline-flex items-center ${className}`}>
      {children}
      <div className={`absolute ${alignClass} ${positionClass} ${widthClass} px-3 py-2 bg-gray-900/95 text-gray-200 text-[10px] font-medium rounded-lg opacity-0 group-hover/tooltip:opacity-100 transition-opacity pointer-events-none z-[100] border border-white/10 shadow-xl backdrop-blur-sm text-center leading-relaxed whitespace-normal`}>
        {content}
        <div className={`absolute ${arrowAlignClass} border-4 border-transparent ${arrowClass}`}></div>
      </div>
    </span>
  );
}

interface FileStatus {
  name: string;
  path: string;
  exists: boolean;
  lastModified: string;
  size: string;
  rowCount: number | null;
  link: string;
  menu: string;
}

interface DataStatusResponse {
  files: FileStatus[];
  update_status: {
    isRunning: boolean;
    lastRun: string;
    progress: string;
  };
}

interface UpdateItem {
  name: string;
  status: 'pending' | 'running' | 'done' | 'error';
}

interface UpdateStatusResponse {
  isRunning: boolean;
  startTime: string | null;
  currentItem: string | null;
  items: UpdateItem[];
}

// getLastBusinessDay helper function
function getLastBusinessDay(): string {
  const today = new Date();
  let date = new Date(today);
  date.setDate(date.getDate() - 1);

  // 주말 건너뛰기
  while (date.getDay() === 0 || date.getDay() === 6) {
    date.setDate(date.getDate() - 1);
  }
  return date.toISOString().split('T')[0];
}

export default function DataStatusPage() {
  const fileDescriptions: Record<string, string> = {
    'Daily Prices': 'KOSPI, KOSDAQ 전 종목의 최근 60일간 일별 시세(OHLCV) 데이터입니다.',
    'Institutional Trend': '전 종목의 최근 30일간 외국인/기관 순매수 수급 동향 데이터입니다.',
    'VCP Signals': '가격 변동성 축소(VCP)와 수급 패턴을 분석하여 포착된 급등 예상 종목 리스트입니다.',
    'AI Analysis': '기본적인 마켓 데이터와 지표를 바탕으로 생성된 1차 AI 시장 분석 리포트입니다.',
    'AI Jongga V2': '실시간 Toss 증권 데이터, 뉴스, 재무제표를 Gemini 3.0이 심층 분석한 종가베팅 추천 종목입니다.',
    'Market Gate': 'KOSPI, KOSDAQ 지수 및 주요 섹터별 등락률을 포함한 시장 전체 현황 데이터입니다.' // 표시용만 유지, 수집 대상 X
  };

  const [data, setData] = useState<DataStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [updateItems, setUpdateItems] = useState<UpdateItem[]>([]);
  const [updateProgress, setUpdateProgress] = useState<string>('');
  const pollingRef = useRef<NodeJS.Timeout | null>(null);

  // 날짜 선택 state (기본값: 오늘 - 실시간)
  const [targetDate, setTargetDate] = useState<string>('');
  const [useTodayMode, setUseTodayMode] = useState(true);

  // 데이터 로드 (전체)
  const loadData = useCallback(async () => {
    try {
      const res = await fetch('/api/system/data-status');
      if (res.ok) {
        setData(await res.json());
      }
    } catch (error) {
      console.error('Failed to load data status:', error);
    }
  }, []);

  // 업데이트 상태만 폴링 (가벼움)
  const pollUpdateStatus = useCallback(async () => {
    try {
      const res = await fetch('/api/system/update-status');
      if (res.ok) {
        const status: UpdateStatusResponse = await res.json();
        setUpdating(status.isRunning);

        // 업데이트 중이 아니면 items를 비워서 오래된 에러 상태가 표시되지 않도록 함
        if (!status.isRunning) {
          setUpdateItems([]);
        } else {
          setUpdateItems(status.items);
        }

        setUpdateProgress(status.currentItem ? `${status.currentItem} 업데이트 중...` : '');

        // 완료되면 폴링 중지 및 데이터 새로고침
        if (!status.isRunning && pollingRef.current) {
          clearInterval(pollingRef.current);
          pollingRef.current = null;
          await loadData();
        }
      }
    } catch (error) {
      console.error('Failed to poll update status:', error);
    }
  }, [loadData]);

  // 폴링 시작
  const startPolling = useCallback(() => {
    if (pollingRef.current) return;
    pollingRef.current = setInterval(pollUpdateStatus, 500);
  }, [pollUpdateStatus]);

  useEffect(() => {
    setLoading(true);
    loadData().finally(() => setLoading(false));

    // 페이지 로드 시 업데이트 상태 확인
    pollUpdateStatus();

    return () => {
      if (pollingRef.current) {
        clearInterval(pollingRef.current);
      }
    };
  }, [loadData, pollUpdateStatus]);

  const [modal, setModal] = useState<{
    isOpen: boolean;
    type: 'default' | 'danger' | 'success';
    title: string;
    content: string;
    onConfirm?: () => void;
    showCancel?: boolean;
  }>({
    isOpen: false, // Start closed
    type: 'default',
    title: '',
    content: '',
    showCancel: false
  });

  const [updatingItem, setUpdatingItem] = useState<string | null>(null);

  // 페이지 로드 시 진행 중인 백그라운드 작업 확인
  useEffect(() => {
    const checkRunningStatus = async () => {
      try {
        const res = await fetch('/api/kr/jongga-v2/status');
        if (res.ok) {
          const data = await res.json();
          // 백엔드에서 실행 중이면 스피너 복구 및 폴링 시작
          if (data.isRunning) {
            setUpdatingItem('AI Jongga V2');

            // 폴링 재개 로직
            const poll = async () => {
              let completed = false;
              while (!completed) {
                await new Promise(r => setTimeout(r, 2000));
                const statusRes = await fetch('/api/kr/jongga-v2/status');
                const statusData = await statusRes.json();

                if (!statusData.isRunning) {
                  completed = true;
                  setUpdatingItem(null);
                  await loadData();
                }
              }
            };
            poll();
          }
        }
      } catch (e) {
        console.error("Failed to check running status:", e);
      }
    };

    checkRunningStatus();
  }, [loadData]);

  // 현재 선택된 날짜 (실시간 모드면 빈 문자열, 아니면 선택된 날짜)
  const getEffectiveTargetDate = () => {
    return useTodayMode ? null : targetDate;
  };

  const handleUpdateSingle = async (fileName: string) => {
    if (updating || updatingItem) return;

    setUpdatingItem(fileName);
    const effectiveDate = getEffectiveTargetDate();

    try {
      let endpoint = '';
      let body: Record<string, unknown> = {};

      // 파일명에 따른 API 엔드포인트 매핑
      if (fileName === 'AI Jongga V2') {
        // AI Jongga V2는 비동기 실행이므로 폴링 필요
        const startRes = await fetch('/api/kr/jongga-v2/run', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ target_date: effectiveDate })
        });

        if (startRes.ok) {
          // 완료될 때까지 폴링 (최대 5분)
          const maxAttempts = 150;
          let attempts = 0;
          let completed = false;

          while (attempts < maxAttempts && !completed) {
            await new Promise(resolve => setTimeout(resolve, 2000));
            const statusRes = await fetch('/api/kr/jongga-v2/status');
            const statusData = await statusRes.json();

            if (!statusData.isRunning) {
              completed = true;
            }
            attempts++;
          }
        }
      } else if (fileName === 'VCP Signals') {
        // VCP Signals도 target_date 지원
        const startRes = await fetch('/api/kr/signals/run', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ target_date: effectiveDate })
        });

        if (!startRes.ok) {
          console.error('Failed to run VCP Signals');
        }
        // VCP는 빠르게 완료됨
        await new Promise(resolve => setTimeout(resolve, 2000));
      } else {
        // 다른 항목들은 동기식 처리
        switch (fileName) {
          case 'Daily Prices':
            endpoint = '/api/kr/init-data';
            body = { type: 'prices', target_date: effectiveDate };
            break;
          case 'Institutional Trend':
            endpoint = '/api/kr/init-data';
            body = { type: 'institutional', target_date: effectiveDate };
            break;
          case 'Market Gate':
            endpoint = '/api/kr/market-gate/update';
            body = { target_date: effectiveDate };
            break;
          case 'AI Analysis':
            endpoint = '/api/kr/refresh';
            body = { target_date: effectiveDate };
            break;
          default:
            throw new Error('Unknown file type');
        }

        const res = await fetch(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body)
        });

        if (!res.ok) {
          console.error(`Failed to update ${fileName}`);
        }
      }

      await loadData(); // 즉시 반영

    } catch (error) {
      console.error(`Update failed for ${fileName}:`, error);
    } finally {
      setUpdatingItem(null);
    }
  };

  const handleUpdateAll = async () => {
    if (updating) return;

    const effectiveDate = getEffectiveTargetDate();

    // 1. 백엔드에 업데이트 시작 알림 & 백그라운드 실행 요청
    try {
      setUpdating(true);
      const res = await fetch('/api/system/start-update', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          items: ['Daily Prices', 'Institutional Trend', 'VCP Signals', 'AI Analysis', 'AI Jongga V2'],
          target_date: effectiveDate // 날짜 전달
        })
      });

      if (!res.ok) {
        throw new Error('Failed to start update');
      }

      // 2. 폴링 시작 (나머지는 백엔드가 알아서 함)
      startPolling();

    } catch (error) {
      console.error('Update failed:', error);
      setUpdating(false);
      alert('업데이트 시작 실패: 서버 로그를 확인하세요.');
    }
  };

  const formatTimeAgo = (isoString: string) => {
    if (!isoString) return '-';
    const date = new Date(isoString);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMins / 60);
    const diffDays = Math.floor(diffHours / 24);

    if (diffDays > 0) return `${diffDays}일 전`;
    if (diffHours > 0) return `${diffHours}시간 ${diffMins % 60}분 전`;
    if (diffMins > 0) return `${diffMins}분 전`;
    if (diffMins > 0) return `${diffMins}분 전`;
    return '방금 전';
  };

  const handleStopUpdate = async () => {
    try {
      await fetch('/api/system/stop-update', { method: 'POST' });
    } catch (e) {
      console.error("Failed to stop update:", e);
    }
  };

  const handleSendMessage = (fileName: string) => {
    if (fileName !== 'AI Jongga V2') return;

    const effectiveDate = getEffectiveTargetDate();
    const confirmMsg = effectiveDate
      ? `${effectiveDate} 기준 종가베팅 메시지를 발송하시겠습니까?`
      : '최신 종가베팅 메시지를 발송하시겠습니까?';

    setModal({
      isOpen: true,
      type: 'default',
      title: '메시지 발송 확인',
      content: confirmMsg,
      showCancel: true,
      onConfirm: () => performSendMessage(effectiveDate)
    });
  };

  const performSendMessage = async (date: string | null) => {
    // Modal loading state handled by closing it or showing spinner? 
    // Ideally we keep it open with loader, but strictly requested just to replace alert.
    // Let's close confirm modal and rely on async result modal.
    setModal(prev => ({ ...prev, isOpen: false }));

    try {
      const res = await fetch('/api/kr/jongga-v2/message', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target_date: date })
      });

      const resData = await res.json();
      if (res.ok) {
        setModal({
          isOpen: true,
          type: 'success',
          title: '발송 성공',
          content: resData.message || '메시지 발송 성공',
          showCancel: false
        });
      } else {
        setModal({
          isOpen: true,
          type: 'danger',
          title: '발송 실패',
          content: `오류: ${resData.error || resData.message || '알 수 없는 오류'}`,
          showCancel: false
        });
      }
    } catch (e) {
      console.error("Failed to send message:", e);
      setModal({
        isOpen: true,
        type: 'danger',
        title: '요청 실패',
        content: '메시지 발송 요청 중 오류가 발생했습니다.',
        showCancel: false
      });
    }
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-emerald-500/20 bg-emerald-500/5 text-xs text-emerald-400 font-medium mb-4">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
            System Status
          </div>
          <h2 className="text-4xl md:text-5xl font-bold tracking-tighter text-white leading-tight mb-2">
            Data <span className="text-transparent bg-clip-text bg-gradient-to-r from-emerald-400 to-cyan-400">Status</span>
          </h2>
          <p className="text-gray-400 text-lg">데이터 파일 상태 및 업데이트 현황</p>
        </div>

        <div className="flex flex-col items-end gap-3">
          {/* Update Items Progress */}
          {updateItems.length > 0 && (
            <div className="flex flex-wrap gap-2 justify-end">
              {updateItems.map((item) => (
                <div
                  key={item.name}
                  className={`flex items-center gap-1.5 px-2 py-1 rounded-lg text-[10px] font-medium border ${item.status === 'done' ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' :
                    item.status === 'running' ? 'bg-blue-500/10 text-blue-400 border-blue-500/20' :
                      item.status === 'error' ? 'bg-red-500/10 text-red-400 border-red-500/20' :
                        'bg-gray-500/10 text-gray-400 border-gray-500/20'
                    }`}
                >
                  {item.status === 'running' && <i className="fas fa-spinner animate-spin text-[8px]"></i>}
                  {item.status === 'done' && <i className="fas fa-check text-[8px]"></i>}
                  {item.status === 'error' && <i className="fas fa-times text-[8px]"></i>}
                  {item.status === 'pending' && <i className="fas fa-clock text-[8px]"></i>}
                  {item.name}
                </div>
              ))}
            </div>
          )}

          {updateProgress && (
            <div className="text-xs text-emerald-400 animate-pulse">
              <i className="fas fa-spinner animate-spin mr-2"></i>
              {updateProgress}
            </div>
          )}

          {/* Date Selector + Update Button */}
          <div className="flex items-center gap-3">
            {/* Date Mode Toggle */}
            <div className="flex items-center bg-[#1c1c1e] rounded-xl border border-white/10 overflow-hidden">
              <button
                onClick={() => setUseTodayMode(true)}
                className={`px-4 py-2.5 text-sm font-medium transition-all ${useTodayMode
                  ? 'bg-emerald-500 text-white'
                  : 'text-gray-400 hover:text-white'
                  }`}
              >
                <i className="fas fa-clock mr-2"></i>
                실시간
              </button>
              <button
                onClick={() => {
                  setUseTodayMode(false);
                  if (!targetDate) setTargetDate(getLastBusinessDay());
                }}
                className={`px-4 py-2.5 text-sm font-medium transition-all ${!useTodayMode
                  ? 'bg-purple-500 text-white'
                  : 'text-gray-400 hover:text-white'
                  }`}
              >
                <i className="fas fa-calendar-alt mr-2"></i>
                날짜 지정
              </button>
            </div>

            {/* Date Picker (only visible when not in today mode) */}
            {!useTodayMode && (
              <input
                type="date"
                value={targetDate}
                onChange={(e) => setTargetDate(e.target.value)}
                className="px-4 py-2 bg-[#1c1c1e] border border-purple-500/30 rounded-xl text-white font-mono text-sm focus:outline-none focus:border-purple-500"
              />
            )}

            <button
              onClick={handleUpdateAll}
              disabled={updating}
              className="flex items-center gap-2 px-5 py-2.5 bg-emerald-500 hover:bg-emerald-600 disabled:bg-emerald-500/50 text-white font-bold rounded-xl transition-all shadow-lg hover:shadow-emerald-500/25"
            >
              <i className={`fas fa-sync-alt ${updating ? 'animate-spin' : ''}`}></i>
              {updating ? 'Updating...' : 'Update All Data'}
            </button>

            {updating && (
              <button
                onClick={handleStopUpdate}
                className="flex items-center gap-2 px-5 py-2.5 bg-red-500 hover:bg-red-600 text-white font-bold rounded-xl transition-all shadow-lg hover:shadow-red-500/25"
              >
                <i className="fas fa-stop"></i>
                Stop
              </button>
            )}
          </div>

          {/* Date indicator */}
          {!useTodayMode && targetDate && (
            <div className="text-xs text-purple-400">
              <i className="fas fa-calendar-check mr-1"></i>
              {targetDate} 기준 데이터 수집
            </div>
          )}
        </div>
      </div>

      {/* Data Files Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {loading ? (
          Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="p-6 rounded-2xl bg-[#1c1c1e] border border-white/10 animate-pulse">
              <div className="h-6 w-32 bg-white/10 rounded mb-4"></div>
              <div className="h-4 w-48 bg-white/10 rounded mb-2"></div>
              <div className="h-4 w-24 bg-white/10 rounded"></div>
            </div>
          ))
        ) : (
          data?.files.map((file) => (
            <div
              key={file.name}
              className="p-6 rounded-2xl bg-[#1c1c1e] border border-white/10 hover:border-emerald-500/30 transition-all group"
            >
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-emerald-500/10 flex items-center justify-center">
                    <i className="fas fa-file-alt text-emerald-400"></i>
                  </div>
                  <div>
                    <h3 className="font-bold text-white flex items-center gap-2">
                      {file.name}
                      {fileDescriptions[file.name] && (
                        <Tooltip content={fileDescriptions[file.name]} wide position="top">
                          <i className="fas fa-info-circle text-gray-600 hover:text-emerald-400 text-xs cursor-help transition-colors"></i>
                        </Tooltip>
                      )}
                    </h3>
                    <p className="text-xs text-gray-500 flex items-center gap-1 mt-0.5 mb-1">
                      <i className="fas fa-link text-[10px] opacity-50"></i>
                      <span className="font-mono opacity-75">{file.path}</span>
                    </p>
                    <p className="text-xs text-gray-500 truncate max-w-[180px]">
                      {file.menu && <span className="text-emerald-400">@ {file.menu}</span>}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {file.name === 'AI Jongga V2' && (
                    <button
                      onClick={() => handleSendMessage(file.name)}
                      className="w-7 h-7 rounded-lg flex items-center justify-center bg-white/5 hover:bg-purple-500/20 text-gray-400 hover:text-purple-400 transition-all"
                      title="Resend Message"
                    >
                      <i className="fas fa-paper-plane text-xs"></i>
                    </button>
                  )}
                  <button
                    onClick={() => handleUpdateSingle(file.name)}
                    disabled={!!updatingItem || updating}
                    className={`w-7 h-7 rounded-lg flex items-center justify-center transition-all ${updatingItem === file.name || updateItems.find(item => item.name === file.name)?.status === 'running'
                      ? 'bg-blue-500/20 text-blue-400'
                      : 'bg-white/5 hover:bg-emerald-500/20 text-gray-400 hover:text-emerald-400'
                      }`}
                    title={`Update ${file.name}`}
                  >
                    <i className={`fas fa-sync-alt text-xs ${updatingItem === file.name || updateItems.find(item => item.name === file.name)?.status === 'running'
                      ? 'animate-spin'
                      : ''
                      }`}></i>
                  </button>
                  <span className={`px-2 py-1 rounded-lg text-xs font-bold ${file.exists
                    ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                    : 'bg-red-500/10 text-red-400 border border-red-500/20'
                    }`}>
                    {file.exists ? 'OK' : 'Missing'}
                  </span>
                </div>
              </div>

              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-500">Last Updated</span>
                  <span className="text-gray-300 font-medium">{formatTimeAgo(file.lastModified)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">File Size</span>
                  <span className="text-gray-300 font-medium">{file.size}</span>
                </div>
                {file.rowCount !== null && (
                  <div className="flex justify-between">
                    <span className="text-gray-500">Records</span>
                    <span className="text-gray-300 font-medium">{file.rowCount.toLocaleString()}</span>
                  </div>
                )}
              </div>

              {file.link && (
                <a
                  href={file.link}
                  className="mt-4 w-full flex items-center justify-center gap-2 px-4 py-2 bg-white/5 hover:bg-white/10 rounded-xl text-sm text-gray-400 hover:text-white transition-colors"
                >
                  View in {file.menu} <i className="fas fa-arrow-right text-xs"></i>
                </a>
              )}
            </div>
          ))
        )}
      </div>

      {/* Path Info */}
      <div className="p-4 rounded-xl bg-[#1c1c1e]/50 border border-white/5">
        <p className="text-xs text-gray-500">
          <i className="fas fa-folder mr-2"></i>
          Data Directory: <code className="text-gray-400">./data/</code>
        </p>
      </div>

      {/* Modal */}
      <Modal
        isOpen={modal.isOpen}
        onClose={() => setModal(prev => ({ ...prev, isOpen: false }))}
        title={modal.title}
        type={modal.type}
        footer={
          <>
            {modal.showCancel && (
              <button
                onClick={() => setModal(prev => ({ ...prev, isOpen: false }))}
                className="px-4 py-2 rounded-lg text-sm text-gray-400 hover:text-white hover:bg-white/5 transition-colors"
              >
                취소
              </button>
            )}
            <button
              onClick={() => {
                if (modal.onConfirm) {
                  modal.onConfirm();
                } else {
                  setModal(prev => ({ ...prev, isOpen: false }));
                }
              }}
              className={`px-4 py-2 rounded-lg text-sm font-bold text-white transition-colors ${modal.type === 'danger' ? 'bg-red-500 hover:bg-red-600' :
                modal.type === 'success' ? 'bg-emerald-500 hover:bg-emerald-600' :
                  'bg-blue-500 hover:bg-blue-600'
                }`}
            >
              {modal.showCancel ? '확인' : '닫기'}
            </button>
          </>
        }
      >
        <p className="whitespace-pre-wrap">{modal.content}</p>
      </Modal>
    </div>
  );
}
