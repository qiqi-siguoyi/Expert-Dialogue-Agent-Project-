import type {
  StreamDone,
  StreamError,
  StreamMeta,
  ToolActivity,
  ToolConfirmation,
} from "../types/api";
import { ApiError } from "./api";

export type StreamEventName =
  | "meta"
  | "delta"
  | "done"
  | "error"
  | "tool_started"
  | "tool_finished"
  | "tool_confirmation_required";

export interface StreamHandlers {
  onMeta(payload: StreamMeta): void;
  onDelta(payload: { content: string }): void;
  onDone(payload: StreamDone): void;
  onError(payload: StreamError): void;
  onToolStarted?(payload: ToolActivity): void;
  onToolFinished?(payload: ToolActivity): void;
  onToolConfirmationRequired?(payload: ToolConfirmation): void;
}

const knownEvents = new Set<StreamEventName>([
  "meta",
  "delta",
  "done",
  "error",
  "tool_started",
  "tool_finished",
  "tool_confirmation_required",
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
    case "tool_started":
      handlers.onToolStarted?.(parsed.data as ToolActivity);
      break;
    case "tool_finished":
      handlers.onToolFinished?.(parsed.data as ToolActivity);
      break;
    case "tool_confirmation_required":
      handlers.onToolConfirmationRequired?.(
        parsed.data as ToolConfirmation,
      );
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
      detail?:
        | string
        | {
            code?: string;
            message?: string;
            status?: string;
            reason?: string | null;
          };
    };
    const detail = payload.detail;
    throw new ApiError(
      typeof detail === "string"
        ? detail
        : detail?.message ?? "请求失败，请稍后重试",
      response.status,
      typeof detail === "object" ? detail?.code : undefined,
      typeof detail === "object" ? detail?.status : undefined,
      typeof detail === "object" ? detail?.reason : undefined,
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
