import React, { useEffect, useRef, useState } from 'react';
import { Modal } from 'antd';

interface PipelineTerminalModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const PipelineTerminalModal: React.FC<PipelineTerminalModalProps> = ({ isOpen, onClose }) => {
  const [logs, setLogs] = useState<string[]>([]);
  const [isRunning, setIsRunning] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    let pollTimer: any = null;

    const startPipeline = async () => {
      try {
        setLogs(["[Orchestrator] 正在初始化任务..."]);
        // 优先使用环境变量 VITE_API_URL，如果没有则使用相对路径 /api，通过 Nginx 反向代理给后端
        const API_BASE_URL = import.meta.env.VITE_API_URL || '/api';
        
        const res = await fetch(`${API_BASE_URL}/trigger-pipeline-stream`, { method: 'POST' });
        if (!res.ok) throw new Error('Failed to start pipeline');
        const data = await res.json();
        const taskId = data.task_id;
        
        let offset = 0;
        
        const poll = async () => {
          if (!active) return;
          try {
            const statusRes = await fetch(`${API_BASE_URL}/pipeline-status/${taskId}?offset=${offset}`);
            if (statusRes.ok) {
              const statusData = await statusRes.json();
              if (statusData.logs && statusData.logs.length > 0) {
                setLogs(prev => [...prev, ...statusData.logs]);
              }
              offset = statusData.next_offset;
              
              if (statusData.status === 'completed' || statusData.status === 'failed') {
                setIsRunning(false);
                return; // stop polling
              }
            }
          } catch (e) {
            console.error('Poll error', e);
          }
          if (active) {
            pollTimer = setTimeout(poll, 2000);
          }
        };
        
        poll();
      } catch (e) {
        console.error(e);
        setLogs(prev => [...prev, "[Error] 启动任务失败，请检查后端服务"]);
        setIsRunning(false);
      }
    };

    if (isOpen) {
      setLogs([]);
      setIsRunning(true);
      startPipeline();
    } else {
      active = false;
      if (pollTimer) clearTimeout(pollTimer);
      setIsRunning(false);
    }

    return () => {
      active = false;
      if (pollTimer) clearTimeout(pollTimer);
    };
  }, [isOpen]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [logs]);

  return (
    <Modal
      title={
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full bg-red-500"></div>
          <div className="w-3 h-3 rounded-full bg-yellow-500"></div>
          <div className="w-3 h-3 rounded-full bg-green-500"></div>
          <span className="ml-4 text-sm text-slate-400 font-mono">pipeline-execution-terminal</span>
        </div>
      }
      open={isOpen}
      onCancel={onClose}
      footer={
        <button 
            onClick={onClose}
            disabled={isRunning}
            className={`text-sm px-3 py-1 rounded transition-colors ${
              isRunning 
                ? 'text-gray-400 cursor-not-allowed border border-gray-200' 
                : 'text-gray-600 hover:text-blue-500 border border-gray-300 hover:border-blue-500 bg-white'
            }`}
          >
            {isRunning ? '正在执行...' : '关闭 (Close)'}
          </button>
      }
      width={800}
      bodyStyle={{ backgroundColor: '#0f172a', padding: 0 }}
      style={{ top: 20 }}
      closable={!isRunning}
      maskClosable={!isRunning}
      className="pipeline-terminal-modal"
    >
        {/* Terminal Body */}
        <div 
          ref={scrollRef}
          className="p-4 h-[500px] overflow-y-auto font-mono text-sm leading-relaxed"
          style={{ color: '#a5b4fc' }}
        >
          {logs.length === 0 ? (
            <div className="text-gray-500 animate-pulse">正在初始化连接...</div>
          ) : (
            logs.map((log, index) => (
              <div key={index} className="break-all whitespace-pre-wrap mb-1">
                {log.includes('[Error]') ? (
                  <span className="text-red-400">{log}</span>
                ) : log.includes('[Orchestrator]') ? (
                  <span className="text-purple-400">{log}</span>
                ) : log.includes('[Collector]') ? (
                  <span className="text-blue-400">{log}</span>
                ) : log.includes('[Processor]') ? (
                  <span className="text-green-400">{log}</span>
                ) : (
                  log
                )}
              </div>
            ))
          )}
          {isRunning && (
            <div className="flex items-center mt-2 text-gray-500">
              <span className="animate-pulse">_</span>
            </div>
          )}
        </div>
    </Modal>
  );
};
