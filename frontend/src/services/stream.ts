import type {
  StreamDone,
  StreamError,
  StreamMeta,
} from "../types/api";
import { ApiError } from "./api";

export type StreamEventName = "meta" | "delta" | "done" | "error";

export interface StreamHandlers {
  onMeta(payload: StreamMeta): void;
  onDelta(payload: { content: string }): void;
  onDone(payload: StreamDone): void;
  onError(payload: StreamError): void;
}

const knownEvents = new Set<StreamEventName>([
  "meta",
  "delta",
  "done",
  "error",
]);

export function parseSseBlock(
  block: string,
): { event: StreamEventName; data: unknown } | null {
  let event = "";
  const dataLines: string[] = [];
  for (const line of block.replace(/\r\n?/g, "\n").split("\n")) {
    if (!line || line.startsWith(":")) continue;
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }
  if (!knownEvents.has(event as StreamEventName) || !dataLines.length) {
    return null;
  }
  try {
    return {
      event: event as StreamEventName,
      data: JSON.parse(dataLines.join("\n")),
    };
  } catch {
    return null;
  }
}

function dispatch(
  parsed: ReturnType<typeof parseSseBlock>,
  handlers: StreamHandlers,
): void {
  if (!parsed) return;
  switch (parsed.event) {
    case "meta":
      handlers.onMeta(parsed.data as StreamMeta);
      break;
    case "delta":
      handlers.onDelta(parsed.data as { content: string });
      break;
    case "done":
      handlers.onDone(parsed.data as StreamDone);
      break;
    case "error":
      handlers.onError(parsed.data as StreamError);
      break;
  }
}

export async function streamChat(
  path: string,
  body: Record<string, unknown>,
  handlers: StreamHandlers,
  signal: AbortSignal,
): Promise<void> {
  const response = await fetch(path, {
    method: "POST",
    credentials: "include",
    signal,
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => ({}))) as {
      detail?: string;
    };
    throw new ApiError(
      payload.detail ?? "请求失败，请稍后重试",
      response.status,
    );
  }
  if (!response.body) {
    throw new ApiError("响应流不可用", response.status);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  const delimiter = /\r?\n\r?\n/;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let match = delimiter.exec(buffer);
    while (match) {
      const block = buffer.slice(0, match.index);
      buffer = buffer.slice(match.index + match[0].length);
      dispatch(parseSseBlock(block), handlers);
      match = delimiter.exec(buffer);
    }
  }
  buffer += decoder.decode();
  if (buffer.trim()) {
    dispatch(parseSseBlock(buffer), handlers);
  }
}
