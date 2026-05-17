'use client';

import { useState, useRef, useEffect } from 'react';

export default function AudioPlayer({ filename }: { filename: string }) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const audioRef = useRef<HTMLAudioElement>(null);

  const togglePlay = () => {
    if (audioRef.current) {
      if (isPlaying) {
        audioRef.current.pause();
      } else {
        audioRef.current.play();
      }
      setIsPlaying(!isPlaying);
    }
  };

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;

    const handleTimeUpdate = () => {
      setProgress((audio.currentTime / audio.duration) * 100);
    };

    const handleEnded = () => {
      setIsPlaying(false);
      setProgress(0);
    };

    audio.addEventListener('timeupdate', handleTimeUpdate);
    audio.addEventListener('ended', handleEnded);

    return () => {
      audio.removeEventListener('timeupdate', handleTimeUpdate);
      audio.removeEventListener('ended', handleEnded);
    };
  }, []);

  const isUrl = filename.startsWith('http://') || filename.startsWith('https://');
  const audioSrc = isUrl ? filename : `/api/audio/${filename}`;
  const downloadName = isUrl ? (filename.split('/').pop()?.split('?')[0] || 'podcast.wav') : filename;

  return (
    <div className="glass-card p-6 rounded-3xl animate-in slide-in-from-bottom-4 fade-in duration-500">
      <div className="flex items-center gap-6">
        <button 
          onClick={togglePlay}
          className="w-16 h-16 rounded-full bg-gradient-to-r from-emerald-400 to-teal-500 text-white flex items-center justify-center shadow-lg shadow-emerald-500/30 hover:scale-105 transition-transform"
        >
          {isPlaying ? (
            <svg className="w-8 h-8" fill="currentColor" viewBox="0 0 24 24"><path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/></svg>
          ) : (
            <svg className="w-8 h-8 ml-2" fill="currentColor" viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>
          )}
        </button>
        
        <div className="flex-1 space-y-2">
          <div className="flex justify-between items-center">
            <h4 className="font-bold text-slate-200">Your Podcast is Ready</h4>
            <a 
              href={audioSrc} 
              download={downloadName}
              target={isUrl ? "_blank" : undefined}
              rel={isUrl ? "noopener noreferrer" : undefined}
              className="text-xs font-medium text-emerald-400 hover:text-emerald-300 flex items-center gap-1"
            >
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" /></svg>
              Download
            </a>
          </div>
          
          <div className="h-2 bg-slate-800 rounded-full overflow-hidden cursor-pointer" onClick={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const percentage = x / rect.width;
            if (audioRef.current && audioRef.current.duration) {
              audioRef.current.currentTime = percentage * audioRef.current.duration;
            }
          }}>
            <div 
              className="h-full bg-emerald-400 transition-all duration-100 ease-linear"
              style={{ width: `${progress || 0}%` }}
            ></div>
          </div>
        </div>
      </div>
      
      {/* Hidden audio element */}
      <audio ref={audioRef} src={audioSrc} preload="metadata" />
    </div>
  );
}
