import { NextRequest } from 'next/server';

const base = process.env.BACKEND_URL || 'http://127.0.0.1:8000';

function mutationOriginAllowed(request: NextRequest) {
  const origin = request.headers.get('origin');
  if (!origin) return false;
  const configured = process.env.DASHBOARD_ALLOWED_ORIGINS
    ?.split(',').map(value => value.trim()).filter(Boolean);
  // Production deployments supply this list explicitly. The fallback accepts
  // only the request's own origin when a local server has not been configured.
  const allowed = configured?.length ? configured : [new URL(request.url).origin];
  return allowed.includes(origin);
}

async function proxy(request: NextRequest, context: {params: Promise<{path: string[]}>}) {
  const {path} = await context.params;
  const endpoint = path.join('/');
  if (!/^(health|stats|coverage|history|reports|sources|documents|connector-bots|directory-status|directory-entries|collect|sources\/[a-f0-9-]+|reports\/[a-f0-9-]+\/review)$/.test(endpoint)) {
    return Response.json({detail:'Unknown newsroom route'}, {status:404});
  }
  if (request.method !== 'GET' && !mutationOriginAllowed(request)) {
    return Response.json({detail:'Cross-origin changes are blocked'}, {status:403});
  }
  if (!process.env.NEWSROOM_API_KEY) {
    return Response.json({detail:'Local newsroom key is missing. Run scripts/local_postgres.py and restart the dashboard.'}, {status:503});
  }
  try {
    const response = await fetch(base + '/api/v1/discovery/' + endpoint + request.nextUrl.search, {
      method: request.method,
      headers: {'X-Newsroom-Key':process.env.NEWSROOM_API_KEY,'Content-Type':'application/json'},
      body: request.method === 'GET' ? undefined : await request.text(),
      cache:'no-store', signal:AbortSignal.timeout(90000),
    });
    if (response.status === 401) {
      return Response.json({detail:'Dashboard credentials changed. Restart the dashboard so it reloads admin-dashboard/.env.local.'}, {status:503});
    }
    const payload = await response.text();
    // Upstream middleware/proxies can return an HTML/plain-text error page.
    // Always return JSON to the client so one bad endpoint cannot crash the
    // entire dashboard with "Unexpected token '<'".
    let body = payload;
    const contentType = response.headers.get('content-type') || '';
    if (!contentType.includes('application/json')) {
      body = JSON.stringify({detail: payload.slice(0, 500) || `Backend returned HTTP ${response.status}`});
    }
    return new Response(body, {
      status:response.status,
      headers:{'Content-Type':'application/json','Cache-Control':'no-store'},
    });
  } catch {
    return Response.json({detail:'Backend unavailable. Start FastAPI and the workspace PostgreSQL server.'}, {status:503});
  }
}
export const GET=proxy;
export const POST=proxy;
export const PATCH=proxy;
