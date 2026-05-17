'use client';

import { useEffect, useRef } from 'react';

export default function ScriptPreview({ script, isGenerating }: { script: string, isGenerating: boolean }) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (containerRef.current && isGenerating) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [script, isGenerating]);

  return (
    <div className="glass-card rounded-3xl overflow-hidden flex flex-col h-80">
      <div className="bg-slate-900/50 p-4 border-b border-slate-700/50 flex items-center justify-between">
        <h3 className="font-semibold text-slate-200 flex items-center gap-2">
          <svg className="w-4 h-4 text-purple-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z" />
          </svg>
          Live Script
        </h3>
        {isGenerating && (
          <span className="flex h-3 w-3 relative">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-purple-400 opacity-75"></span>
            <span className="relative inline-flex rounded-full h-3 w-3 bg-purple-500"></span>
          </span>
        )}
      </div>
      <div 
        ref={containerRef}
        className="p-6 flex-1 overflow-y-auto font-mono text-sm leading-relaxed text-slate-300"
      >
        {script ? (
          <div className="whitespace-pre-wrap">{script}</div>
        ) : (
          <div className="h-full flex items-center justify-center text-slate-500 italic">
            Waiting for agents to draft the script...
          </div>
        )}
      </div>
    </div>
  );
}
