import { NextResponse } from 'next/server';

export const dynamic = 'force-dynamic';

export async function POST(req: Request) {
  try {
    const formData = await req.formData();
    
    // Proxy to ADK Backend
    const backendUrl = process.env.ADK_BACKEND_URL || 'http://localhost:8080';
    const response = await fetch(`${backendUrl}/upload`, {
      method: 'POST',
      body: formData,
      // Let fetch handle boundary headers automatically
    });

    if (!response.ok) {
      const errorText = await response.text();
      console.error('Backend upload failed:', errorText);
      return NextResponse.json({ error: 'Backend upload failed' }, { status: response.status });
    }

    // Proxy the stream back to the client
    return new NextResponse(response.body, {
      headers: {
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-cache, no-transform',
        'Connection': 'keep-alive',
      },
    });
  } catch (error) {
    console.error('Upload proxy error:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}
