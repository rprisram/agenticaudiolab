'use client';

import { useReducer, useState, useRef, useEffect } from 'react';
import { pipelineReducer, initialPipelineData } from '@/lib/pipeline-reducer';
import UploadZone from '@/components/UploadZone';
import PipelineStatus from '@/components/PipelineStatus';
import ScriptPreview from '@/components/ScriptPreview';
import AudioPlayer from '@/components/AudioPlayer';

export default function Home() {
  const [state, dispatch] = useReducer(pipelineReducer, initialPipelineData);
  const [topic, setTopic] = useState('');
  const eventSourceRef = useRef<EventSource | null>(null);

  const handleUploadComplete = (uploadId: string) => {
    dispatch({ type: 'UPLOAD_SUCCESS', payload: uploadId });
  };

  const startPipeline = async () => {
    if (!state.uploadId || !state.corpusReady || !topic) return;

    dispatch({ type: 'GENERATION_START' });

    try {
      const runRes = await fetch('/api/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: topic,
          upload_id: state.uploadId,
        }),
      });

      if (!runRes.ok) {
        throw new Error('Failed to start pipeline');
      }

      // Read the SSE stream directly
      const reader = runRes.body?.getReader();
      if (!reader) throw new Error('Failed to start stream');

      const decoder = new TextDecoder();
      let buffer = '';
      let fullScript = '';
      let scriptStatsDispatched = false;

      dispatch({ type: 'PIPELINE_EVENT', payload: { event: 'pipeline_started' } });

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const dataStr = line.replace('data: ', '').trim();
            if (!dataStr) continue;

            try {
              const data = JSON.parse(dataStr);
              const author = data.author || '';
              const part = data.content?.parts?.[0];
              const contentText = part?.text || '';
              const hasFunctionCall = !!(part?.function_call || part?.functionCall || data.content?.parts?.some((p: any) => p.function_call || p.functionCall));
              const isAgentComplete = !!(data.actions?.endOfAgent || data.actions?.end_of_agent || data.finishReason === 'STOP');

              // 1. Context Retrieval Stage
              if (author === 'ner_agent_v2') {
                if (isAgentComplete) {
                  dispatch({ type: 'PIPELINE_EVENT', payload: { event: 'agent_progress', data: `[NER Agent] : Extracted NER Entities` } });
                }
              } else if (author === 'google_search_agent_v2' || author === 'google_search_agent') {
                if (isAgentComplete) {
                  dispatch({ type: 'PIPELINE_EVENT', payload: { event: 'agent_progress', data: `[Google Search] : Enhanced with Google Insights` } });
                }
              } else if (author === 'vertex_search_agent_v2' || author === 'retrieval_agent_v3' || author === 'vertex_search_agent') {
                if (!contentText && !hasFunctionCall && !isAgentComplete) {
                  dispatch({ type: 'PIPELINE_EVENT', payload: { event: 'parallel_started' } });
                } else if (isAgentComplete) {
                  dispatch({ type: 'PIPELINE_EVENT', payload: { event: 'agent_progress', data: `[Vertex AI Search] : Extracted Vertex AI RAG Context` } });
                }
              }

              // 2. Multi-Agent Scripting Stage
              if (author === 'script_generation_agent') {
                if (contentText) {
                  fullScript += contentText;
                  if (!scriptStatsDispatched && fullScript.length > 100) {
                    scriptStatsDispatched = true;
                    const wCount = fullScript.split(/\s+/).filter((w: string) => w.length > 0).length;
                    const sCount = (fullScript.match(/[.!?]+/g) || []).length;
                    dispatch({ type: 'PIPELINE_EVENT', payload: { event: 'agent_progress', data: `[Script Generation]: Script generated: ${wCount} words, ${sCount} dialogue lines` } });
                  }
                  dispatch({ type: 'SCRIPT_DELTA', payload: contentText });
                }
              }

              // 3. Neural Audio Synthesis Stage (via MCP)
              if (author === 'tts_agent' || author === 'start_tts_generation') {
                const customMeta = data.customMetadata || data.custom_metadata;
                if (customMeta) {
                  if (customMeta.is_progress) {
                    const match = customMeta.status_text?.match(/Progress (\d+)\/(\d+)/);
                    if (match) {
                      dispatch({ type: 'TTS_PROGRESS', payload: { completed: parseInt(match[1], 10), total: parseInt(match[2], 10), message: customMeta.status_text } });
                    } else {
                      dispatch({ type: 'PIPELINE_EVENT', payload: { event: 'agent_progress', data: customMeta.status_text } });
                    }
                  }
                  if (customMeta.audio_url) {
                    dispatch({ type: 'GENERATION_COMPLETE', payload: customMeta.audio_url });
                  }
                } else if (contentText) {
                  // Fallback for regular text updates from TTS agent
                  dispatch({ type: 'PIPELINE_EVENT', payload: { event: 'agent_progress', data: `[Audio Synthesis]: ${contentText}` } });
                }
              }
            } catch (e) {
              console.error('Failed to parse SSE data', e, dataStr);
            }
          }
        }
      }

    } catch (err: any) {
      dispatch({ type: 'SET_ERROR', payload: err.message || 'Connection lost. Please try again.' });
    }
  };

  return (
    <main className="min-h-screen p-8 md:p-24 max-w-6xl mx-auto space-y-8">
      <header className="space-y-4 text-center mb-12">
        <h1 className="text-5xl md:text-7xl font-extrabold tracking-tight text-gradient">
          Agentic Audio Lab
        </h1>
        <p className="text-xl text-slate-400 font-medium max-w-2xl mx-auto">
          Upload documents and let our multi-agent pipeline synthesize them into a professional podcast.
        </p>
      </header>

      {/* Inputs Section - 2 columns */}
      <section className="grid grid-cols-1 md:grid-cols-2 gap-8 items-start">
        <div className="glass-card p-8 rounded-3xl transition-all duration-300 hover:shadow-primary/10 hover:shadow-2xl h-full">
          <h2 className="text-2xl font-bold mb-6 flex items-center gap-3">
            <div className="w-8 h-8 rounded-full bg-indigo-500/20 flex items-center justify-center text-indigo-400">1</div>
            Knowledge Base
          </h2>
          <UploadZone onUploadComplete={handleUploadComplete} onIndexingReady={() => dispatch({ type: 'INDEXING_PROGRESS', payload: { corpus_ready: true } })} />

          {state.uploadId && (
            <div className="mt-6 flex items-center gap-3 text-sm">
              <div className={`w-2 h-2 rounded-full ${state.corpusReady ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400 animate-pulse'}`} />
              <span className="text-slate-300">
                {state.corpusReady ? 'Vector store ready' : 'Indexing documents...'}
              </span>
            </div>
          )}
        </div>

        <div className={`glass-card p-8 rounded-3xl transition-all duration-500 h-full ${!state.corpusReady ? 'opacity-50 pointer-events-none' : ''}`}>
          <h2 className="text-2xl font-bold mb-6 flex items-center gap-3">
            <div className="w-8 h-8 rounded-full bg-purple-500/20 flex items-center justify-center text-purple-400">2</div>
            Generation Topic
          </h2>
          <div className="space-y-4 flex flex-col justify-between h-[calc(100%-4rem)]">
            <input
              type="text"
              placeholder="What should the podcast focus on?"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              className="w-full bg-slate-900/50 border border-slate-700/50 rounded-xl px-4 py-3 text-slate-200 placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-500/50 transition-all"
            />
            <div className="flex gap-4 mt-auto">
              <button
                onClick={startPipeline}
                disabled={!topic || state.pipelineStarted}
                className="flex-1 bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-medium py-3 rounded-xl hover:from-indigo-400 hover:to-purple-500 transition-all disabled:opacity-50 disabled:cursor-not-allowed shadow-lg shadow-indigo-500/25 active:scale-[0.98]"
              >
                {state.pipelineStarted ? 'Generating...' : state.audioFilename ? 'Generate Again' : 'Synthesize Podcast'}
              </button>
              {state.audioFilename && (
                <button
                  onClick={() => {
                    dispatch({ type: 'RESET_QUERY' });
                    setTopic('');
                  }}
                  className="px-6 bg-slate-800 text-slate-300 font-medium py-3 rounded-xl hover:bg-slate-700 transition-all border border-slate-700 active:scale-[0.98]"
                >
                  Reset
                </button>
              )}
            </div>
          </div>
          {state.error && <p className="text-red-400 mt-4 text-sm bg-red-400/10 p-3 rounded-lg border border-red-400/20">{state.error}</p>}
        </div>
      </section>

      {/* Orchestration Section - Full Width */}
      {(state.pipelineStarted || state.audioFilename) && (
        <section>
          <PipelineStatus data={state} />
        </section>
      )}

      {/* Outputs Section - Full Width */}
      <section className="space-y-8">
        {state.audioFilename && (
          <AudioPlayer filename={state.audioFilename} />
        )}

        {(state.script || state.pipelineStarted) && (
          <ScriptPreview script={state.script} isGenerating={state.pipelineStarted} />
        )}
      </section>
    </main>
  );
}
