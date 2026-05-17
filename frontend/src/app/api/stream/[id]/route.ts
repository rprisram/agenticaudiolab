import { NextResponse } from 'next/server';

export const dynamic = 'force-dynamic';

export async function GET(req: Request, { params }: { params: { id: string } }) {
  const { id } = await params;
  const backendUrl = process.env.ADK_BACKEND_URL || 'http://localhost:8080';
  
  try {
    const backendStreamResponse = await fetch(`${backendUrl}/run/${id}/stream`, {
      headers: {
        Accept: 'text/event-stream',
      },
      // Important to allow streaming without buffering
      // Note: next.js fetch cache is automatically disabled for stream response based on cache: 'no-store' implicitly for force-dynamic
    });

    if (!backendStreamResponse.ok) {
      return NextResponse.json({ error: 'Failed to connect to stream' }, { status: backendStreamResponse.status });
    }

    // Proxy the stream
    return new NextResponse(backendStreamResponse.body, {
      headers: {
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-cache, no-transform',
        'Connection': 'keep-alive',
      },
    });
  } catch (error) {
    console.error('Stream proxy error:', error);
    return NextResponse.json({ error: 'Internal stream error' }, { status: 500 });
  }
}
