import { NextResponse } from 'next/server';

export async function POST(req: Request) {
  try {
    const body = await req.json();

    // Proxy to ADK Backend
    const backendUrl = process.env.ADK_BACKEND_URL || 'http://localhost:8080';

    // Create a new session via ADK's session management endpoint
    const createSessionRes = await fetch(`${backendUrl}/apps/podcast_agent/users/user/sessions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    });

    let sessionId = crypto.randomUUID();
    if (createSessionRes.ok) {
      const sessionData = await createSessionRes.json();
      sessionId = sessionData.id;
    }

    // Google ADK expects the payload to match AgentRunRequest schema
    const adkPayload = {
      appName: "podcast_agent",
      userId: "user",
      sessionId: sessionId,
      new_message: {
        role: "user",
        parts: [{ text: body.query }]
      },
      state_delta: {
        upload_id: body.upload_id
      }
    };


    // Use the streaming endpoint
    const response = await fetch(`${backendUrl}/run_sse`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(adkPayload),
    });

    if (!response.ok) {
      const errorText = await response.text();
      console.error('Backend run failed:', errorText);
      return NextResponse.json({ error: 'Backend run failed' }, { status: response.status });
    }

    // Proxy the Server-Sent Events stream from the backend
    return new NextResponse(response.body, {
      headers: {
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-cache, no-transform',
        'Connection': 'keep-alive',
      },
    });
  } catch (error) {
    console.error('Run proxy error:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}
