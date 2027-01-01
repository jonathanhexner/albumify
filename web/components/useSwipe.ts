"use client";
/** One-finger swipes on the photo view (mock v7 gap G4): left / right for the next / previous photo, down to close.
 * Pointer events cover touch, pen and mouse; the photo follows the finger while it moves. */
import { useRef, useState, type PointerEvent } from "react";

export const SWIPE_PX = 50;
export const CLOSE_PX = 90;

export interface SwipeActions {
  onLeft: () => void;
  onRight: () => void;
  onDown: () => void;
  onTap: () => void;
}

export type Gesture = "left" | "right" | "down" | "tap" | "none";

/** What a finished drag means. */
export function gestureOf(dx: number, dy: number): Gesture {
  const ax = Math.abs(dx);
  const ay = Math.abs(dy);
  if (ax < 8 && ay < 8) return "tap";
  if (ax >= SWIPE_PX && ax > ay) return dx < 0 ? "left" : "right";
  if (dy >= CLOSE_PX && dy > ax) return "down";
  return "none";
}

export function useSwipe(actions: SwipeActions) {
  const start = useRef<{ x: number; y: number; id: number } | null>(null);
  const [offset, setOffset] = useState({ x: 0, y: 0 });

  function onPointerDown(e: PointerEvent<HTMLElement>) {
    // a press on a button inside the stage (previous / next) stays a button press
    if (e.button !== 0 || (e.target as HTMLElement).closest("button, a")) return;
    start.current = { x: e.clientX, y: e.clientY, id: e.pointerId };
    e.currentTarget.setPointerCapture?.(e.pointerId);
  }

  function onPointerMove(e: PointerEvent<HTMLElement>) {
    const s = start.current;
    if (!s || s.id !== e.pointerId) return;
    const dx = e.clientX - s.x;
    const dy = e.clientY - s.y;
    setOffset(Math.abs(dx) > Math.abs(dy) ? { x: dx, y: 0 } : { x: 0, y: Math.max(0, dy) });
  }

  function onPointerUp(e: PointerEvent<HTMLElement>) {
    const s = start.current;
    start.current = null;
    setOffset({ x: 0, y: 0 });
    if (!s || s.id !== e.pointerId) return;
    const handlers: Record<Gesture, () => void> = {
      left: actions.onLeft,
      right: actions.onRight,
      down: actions.onDown,
      tap: actions.onTap,
      none: () => undefined,
    };
    handlers[gestureOf(e.clientX - s.x, e.clientY - s.y)]();
  }

  function onPointerCancel() {
    start.current = null;
    setOffset({ x: 0, y: 0 });
  }

  return { offset, handlers: { onPointerDown, onPointerMove, onPointerUp, onPointerCancel } };
}
