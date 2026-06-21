import { spawn } from 'child_process';

function startService(command, args, name) {
  console.log(`[${name}] Starting: ${command} ${args.join(' ')}`);
  
  // Explicitly inject PYTHONPATH so Python resolves the 'app' module under backend folder
  const env = { ...process.env, PYTHONPATH: 'backend' };

  // Use shell to ensure commands are executed properly within the environment
  const proc = spawn(command, args, { shell: true, env });

  proc.stdout.on('data', (data) => {
    const lines = data.toString().trim().split('\n');
    lines.forEach(line => {
      if (line) console.log(`[${name}] ${line}`);
    });
  });

  proc.stderr.on('data', (data) => {
    const lines = data.toString().trim().split('\n');
    lines.forEach(line => {
      if (line) console.error(`[${name} ERROR] ${line}`);
    });
  });

  proc.on('close', (code) => {
    console.log(`[${name}] Exited with code ${code}`);
  });

  proc.on('error', (err) => {
    console.error(`[${name}] Failed to start:`, err);
  });

  return proc;
}

// 1. Launch FastAPI Backend on port 8000
const backend = startService('python3', ['-m', 'uvicorn', 'backend.app.main:app', '--host', '0.0.0.0', '--port', '8000'], 'Backend');

// 2. Launch Streamlit Frontend on port 3000 (bind to externally routed port)
const frontend = startService('python3', ['-m', 'streamlit', 'run', 'frontend/app.py', '--server.port', '3000', '--server.address', '0.0.0.0', '--server.headless', 'true'], 'Frontend');

function shutdown() {
  console.log('Shutting down services...');
  backend.kill('SIGTERM');
  frontend.kill('SIGTERM');
  process.exit(0);
}

process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);
