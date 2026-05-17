'use client';

import { useState, useRef } from 'react';

export default function UploadZone({ 
  onUploadComplete, 
  onIndexingReady 
}: { 
  onUploadComplete: (id: string) => void;
  onIndexingReady: () => void;
}) {
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleUpload = async (fileToUpload: File) => {
    setIsUploading(true);
    const formData = new FormData();
    formData.append('file', fileToUpload);

    try {
      const res = await fetch('/api/upload', {
        method: 'POST',
        body: formData,
      });

      if (!res.ok) throw new Error('Upload failed');
      
      const reader = res.body?.getReader();
      const decoder = new TextDecoder();
      
      if (reader) {
        let isDone = false;
        while (!isDone) {
          const { value, done } = await reader.read();
          isDone = done;
          if (value) {
            const chunk = decoder.decode(value, { stream: true });
            const lines = chunk.split('\n');
            for (const line of lines) {
              if (line.startsWith('data: ')) {
                try {
                  const data = JSON.parse(line.slice(6));
                  if (data.type === 'upload_complete') {
                    onUploadComplete(data.upload_id);
                    onIndexingReady();
                  } else if (data.type === 'upload_error') {
                    throw new Error(data.error);
                  }
                } catch (e) {
                  // ignore JSON parse errors for incomplete chunks
                }
              }
            }
          }
        }
      }

    } catch (err) {
      console.error(err);
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div 
      className={`border-2 border-dashed rounded-2xl p-8 text-center transition-all duration-300 ${
        isDragging ? 'border-indigo-400 bg-indigo-500/10' : 'border-slate-700 hover:border-slate-500 hover:bg-slate-800/30'
      }`}
      onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setIsDragging(false);
        const dropped = e.dataTransfer.files[0];
        if (dropped) {
          setFile(dropped);
          handleUpload(dropped);
        }
      }}
    >
      <input 
        type="file" 
        className="hidden" 
        ref={fileInputRef}
        onChange={(e) => {
          const selected = e.target.files?.[0];
          if (selected) {
            setFile(selected);
            handleUpload(selected);
          }
        }}
      />
      <div className="flex flex-col items-center justify-center space-y-4">
        <div className="w-16 h-16 rounded-full bg-slate-800 flex items-center justify-center text-slate-400">
          <svg className="w-8 h-8" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
          </svg>
        </div>
        <div>
          {isUploading ? (
            <p className="text-indigo-400 font-medium animate-pulse">Uploading and Indexing...</p>
          ) : file ? (
            <p className="text-emerald-400 font-medium">{file.name}</p>
          ) : (
            <>
              <p className="text-slate-300 font-medium">Drag & drop your document</p>
              <p className="text-slate-500 text-sm mt-1">PDF, TXT, or Markdown up to 10MB</p>
            </>
          )}
        </div>
        {!isUploading && !file && (
          <button 
            onClick={() => fileInputRef.current?.click()}
            className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-sm font-medium transition-colors"
          >
            Browse Files
          </button>
        )}
      </div>
    </div>
  );
}
