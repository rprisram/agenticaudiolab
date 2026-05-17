import { NextResponse } from 'next/server';

export async function GET(req: Request, { params }: { params: { filename: string } }) {
  const { filename } = await params;
  const backendUrl = process.env.ADK_BACKEND_URL || 'http://localhost:8080';
  
  try {
    const audioResponse = await fetch(`${backendUrl}/audio/${filename}`);

    if (!audioResponse.ok) {
      // It might be a redirect or error
      if (audioResponse.status === 302 || audioResponse.status === 307) {
        return NextResponse.redirect(audioResponse.headers.get('location') || '');
      }
      return NextResponse.json({ error: 'Audio not found' }, { status: audioResponse.status });
    }

    // Proxy the audio stream
    return new NextResponse(audioResponse.body, {
      headers: {
        'Content-Type': 'audio/wav',
        'Content-Disposition': `attachment; filename="${filename}"`,
      },
    });
  } catch (error) {
    console.error('Audio proxy error:', error);
    return NextResponse.json({ error: 'Internal error fetching audio' }, { status: 500 });
  }
}
