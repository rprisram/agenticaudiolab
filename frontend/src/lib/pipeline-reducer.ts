export type PipelineState = 
  | 'idle' 
  | 'uploading' 
  | 'indexing' 
  | 'ready' 
  | 'generating' 
  | 'done'
  | 'error';

export interface PipelineData {
  uploadId: string | null;
  corpusReady: boolean;
  pipelineStarted: boolean;
  parallelStarted: boolean;
  agentProgress: string[];
  script: string;
  totalSentences: number;
  completedSentences: number;
  ttsProgress: string[];
  audioFilename: string | null;
  error: string | null;
}

export type PipelineAction = 
  | { type: 'SET_STATE'; payload: PipelineState }
  | { type: 'UPLOAD_START' }
  | { type: 'UPLOAD_SUCCESS'; payload: string }
  | { type: 'INDEXING_PROGRESS'; payload: { corpus_ready: boolean } }
  | { type: 'GENERATION_START' }
  | { type: 'PIPELINE_EVENT'; payload: any }
  | { type: 'SCRIPT_DELTA'; payload: string }
  | { type: 'TTS_PROGRESS'; payload: { total: number, completed: number, message?: string } }
  | { type: 'GENERATION_COMPLETE'; payload: string }
  | { type: 'SET_ERROR'; payload: string }
  | { type: 'RESET' }
  | { type: 'RESET_QUERY' };

export const initialPipelineData: PipelineData = {
  uploadId: null,
  corpusReady: false,
  pipelineStarted: false,
  parallelStarted: false,
  agentProgress: [],
  script: '',
  totalSentences: 0,
  completedSentences: 0,
  ttsProgress: [],
  audioFilename: null,
  error: null,
};

export function pipelineReducer(state: PipelineData, action: PipelineAction): PipelineData {
  switch (action.type) {
    case 'UPLOAD_START':
      return { ...state, error: null };
    case 'UPLOAD_SUCCESS':
      return { ...state, uploadId: action.payload };
    case 'INDEXING_PROGRESS':
      return { ...state, corpusReady: action.payload.corpus_ready };
    case 'GENERATION_START':
      return { ...state, pipelineStarted: true, parallelStarted: true, agentProgress: ['[Pipeline] : Orchestrating multi-agent retrieval...'], script: '', totalSentences: 0, completedSentences: 0, ttsProgress: [], audioFilename: null, error: null };
    case 'PIPELINE_EVENT':
      const event = action.payload;
      if (event.event === 'parallel_started') {
        return { ...state, parallelStarted: true };
      }
      if (event.event === 'agent_progress') {
        if (state.agentProgress.includes(event.data)) {
          return state;
        }
        return { ...state, agentProgress: [...state.agentProgress, event.data] };
      }
      return state;
    case 'SCRIPT_DELTA':
      return { ...state, script: state.script + action.payload };
    case 'TTS_PROGRESS':
      const newProgress = action.payload.message;
      const isDuplicate = newProgress ? state.ttsProgress.includes(newProgress) : false;
      return { 
        ...state, 
        totalSentences: action.payload.total, 
        completedSentences: action.payload.completed,
        ttsProgress: (newProgress && !isDuplicate) ? [...state.ttsProgress, newProgress] : state.ttsProgress
      };
    case 'GENERATION_COMPLETE':
      return { ...state, audioFilename: action.payload, pipelineStarted: false, parallelStarted: false };
    case 'SET_ERROR':
      return { ...state, error: action.payload };
    case 'RESET':
      return initialPipelineData;
    case 'RESET_QUERY':
      return { 
        ...initialPipelineData, 
        uploadId: state.uploadId, 
        corpusReady: state.corpusReady 
      };
    default:
      return state;
  }
}
