import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { WebSocketServer, WebSocket } from 'ws';
import { GoogleGenAI } from '@google/genai';

const here = path.dirname(fileURLToPath(import.meta.url));
const cfgPath = process.env.GEMINI_LIVE_CONFIG_PATH || path.resolve(process.cwd(), '..', 'gemini_live_config.json');
const cliModelsPath = process.env.GEMINI_CLI_MODELS_PATH || 'C:/@delta/ms1/tools/Gemini_CLI/pi/models.json';
const server = http.createServer((req, res) => {
  if (req.url === '/health') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end('{"service":"gemini-live-bridge"}');
    return;
  }
  res.writeHead(404);
  res.end();
});
const wss = new WebSocketServer({ server, path: '/live' });
wss.on('connection', async client => {
  let session;
  let ai;
  const send = value => client.readyState === WebSocket.OPEN && client.send(JSON.stringify(value));
  try {
    const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
    if (!cfg.api_key) throw new Error('API key missing in Gemini Live settings.');
    ai = new GoogleGenAI({ apiKey: cfg.api_key, httpOptions: { apiVersion: 'v1beta' } });
    session = await ai.live.connect({
      model: cfg.model || 'gemini-4-live',
      config: {
        responseModalities: ['AUDIO'], inputAudioTranscription: {}, outputAudioTranscription: {},
        systemInstruction: 'Be a concise helpful voice assistant. Understand English and Bangla and reply naturally in the language the user speaks.'
      },
      callbacks: {
        onmessage: message => {
          const content = message.serverContent;
          if (content?.inputTranscription?.text) send({ type: 'transcript', role: 'user', text: content.inputTranscription.text });
          if (content?.outputTranscription?.text) send({ type: 'transcript', role: 'assistant', text: content.outputTranscription.text });
          for (const part of content?.modelTurn?.parts || []) if (part.inlineData?.data) send({ type: 'audio', data: part.inlineData.data, mimeType: part.inlineData.mimeType || 'audio/pcm;rate=24000' });
          if (content?.turnComplete) send({ type: 'turnComplete' });
        },
        onerror: error => send({ type: 'error', message: error.message || String(error) })
      }
    });
    send({ type: 'status', status: 'Connected · Ready' });
    try {
      const catalog = JSON.parse(fs.readFileSync(cliModelsPath, 'utf8'));
      const models = catalog.providers?.['google-failover']?.models || [];
      send({ type: 'cliModels', models: models.filter(model => typeof model.id === 'string').map(({ id, name }) => ({ id, name: name || id })) });
    } catch { send({ type: 'cliModels', models: [] }); }
    client.on('message', async raw => {
      try {
        const message = JSON.parse(raw);
        if (message.type === 'audio') session.sendRealtimeInput({ audio: { data: message.data, mimeType: 'audio/pcm;rate=16000' } });
        else if (message.type === 'text') session.sendRealtimeInput({ text: message.text });
        else if (message.type === 'textModel') {
          const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
          const history = (Array.isArray(message.messages) ? message.messages : []).slice(-24)
            .filter(item => typeof item?.text === 'string' && ['user', 'assistant'].includes(item.role))
            .map(item => ({ role: item.role === 'assistant' ? 'model' : 'user', parts: [{ text: item.text }] }));
          if (!history.length || history.at(-1).role !== 'user') throw new Error('A user message is required.');
          const result = await ai.models.generateContent({
            model: ['gemini-3.5-flash-lite','gemini-3.5-flash','gemini-3.1-flash-lite','gemini-3.8-flash'].includes(message.model) ? message.model : (cfg.text_model || 'gemini-3.5-flash-lite'),
            contents: history,
            config: { systemInstruction: 'Be a concise, helpful assistant. Understand English and Bangla and reply naturally in the language the user uses.' }
          });
          send({ type: 'textReply', text: result.text || '' });
        }
        else if (message.type === 'cliModel') {
          const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
          const proxyUrl = cfg.cli_proxy_url || 'http://127.0.0.1:8765';
          const proxyKey = cfg.cli_proxy_key || '';
          if (!proxyKey) throw new Error('Gemini CLI proxy key is missing in local Gemini Live settings.');
          const history = (Array.isArray(message.messages) ? message.messages : []).slice(-24)
            .filter(item => typeof item?.text === 'string' && ['user', 'assistant'].includes(item.role))
            .map(item => ({ role: item.role === 'assistant' ? 'model' : 'user', parts: [{ text: item.text }] }));
          if (!history.length || history.at(-1).role !== 'user') throw new Error('A user message is required.');
          const catalog = JSON.parse(fs.readFileSync(cliModelsPath, 'utf8'));
          const availableModels = catalog.providers?.['google-failover']?.models || [];
          const model = availableModels.some(item => item.id === message.model) ? message.model : (availableModels[0]?.id || 'gemini-3.5-flash-lite');
          const response = await fetch(`${proxyUrl.replace(/\/$/, '')}/v1beta/models/${encodeURIComponent(model)}:generateContent`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'x-goog-api-key': proxyKey },
            body: JSON.stringify({ contents: history, systemInstruction: { parts: [{ text: 'Be a concise, helpful assistant. Understand English and Bangla and reply naturally in the language the user uses.' }] } })
          });
          const payload = await response.json();
          if (!response.ok) throw new Error(payload?.error?.message || `Gemini CLI proxy returned HTTP ${response.status}.`);
          const text = (payload.candidates?.[0]?.content?.parts || []).map(part => part.text || '').join('');
          send({ type: 'textReply', text });
        }
      } catch (error) {
        send({ type: 'error', message: error.message || String(error) });
      }
    });
  } catch (error) {
    send({ type: 'error', message: error.message || String(error) });
  }
  client.on('close', () => { try { session?.close(); } catch {} });
});
server.listen(18765, '127.0.0.1', () => console.log('Gemini bridge listening at 127.0.0.1:18765'));


