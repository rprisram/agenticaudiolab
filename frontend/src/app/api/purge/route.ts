import { NextResponse } from 'next/server';

export async function DELETE(req: Request) {
  try {
    const backendUrl = process.env.ADK_BACKEND_URL || 'http://localhost:8080';
    const response = await fetch(`${backendUrl}/purge`, {
      method: 'DELETE',
    });

    if (!response.ok) {
      const errorText = await response.text();
      console.error('Backend purge failed:', errorText);
      return NextResponse.json({ error: 'Backend purge failed' }, { status: response.status });
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    console.error('Purge proxy error:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}
