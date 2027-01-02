"use client";
/** "Choose photos": the system's photo picker, several at once. On a phone, image/* opens the photo library. */
import { useRef, type ReactNode } from "react";

interface Props {
  label: string;
  onFiles: (files: File[]) => void;
  solid?: boolean;
  testId?: string;
}

function usePicker(onFiles: (files: File[]) => void) {
  const input = useRef<HTMLInputElement>(null);
  const field = (
    <input ref={input} type="file" multiple hidden accept="image/*,.heic,.heif"
      onChange={(e) => {
        const files = [...(e.target.files ?? [])];
        e.target.value = "";
        if (files.length) onFiles(files);
      }} />
  );
  return { open: () => input.current?.click(), field };
}

export function PickButton({ label, onFiles, solid = true, testId }: Props) {
  const { open, field } = usePicker(onFiles);
  return (
    <>
      <button type="button" className={solid ? "tap solid big" : "tap outline"} onClick={open} data-testid={testId}>{label}</button>
      {field}
    </>
  );
}

/** The same picker behind a button with an icon (Albums page). */
export function PickButtonIcon({ label, onFiles, icon, testId }: Props & { icon: ReactNode }) {
  const { open, field } = usePicker(onFiles);
  return (
    <>
      <button type="button" className="tap solid" onClick={open} data-testid={testId}>{icon}{label}</button>
      {field}
    </>
  );
}
