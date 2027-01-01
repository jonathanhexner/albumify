"use client";
/** The name, edited in place (mock v7 gap G14): tap the name (or "Add a name"), type, Enter. 3 taps, as Google. */
import { useState, useTransition, type FormEvent } from "react";

interface Words {
  add: string;
  label: string;
  save: string;
  cancel: string;
  saved: string;
}

interface Result {
  ok: boolean;
  name?: string;
  error?: string;
}

interface Props {
  albumId: string;
  personId: string;
  name: string | null;
  words: Words;
  action: (albumId: string, personId: string, name: string) => Promise<Result>;
}

export function NameEditor({ albumId, personId, name, words, action }: Props) {
  const [current, setCurrent] = useState(name);
  const [editing, setEditing] = useState(false);
  const [status, setStatus] = useState("");
  const [pending, start] = useTransition();

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const typed = String(new FormData(e.currentTarget).get("name") ?? "");
    start(async () => {
      const result = await action(albumId, personId, typed);
      setStatus(result.ok ? words.saved : result.error ?? "");
      if (!result.ok) return;
      setCurrent(result.name ?? typed);
      setEditing(false);
    });
  }

  if (!editing) {
    return (
      <>
        <button type="button" className={current ? "tap name-btn" : "tap name-btn unnamed"} onClick={() => setEditing(true)}>
          {current ?? words.add}
        </button>
        <p className="status" role="status">{status}</p>
      </>
    );
  }
  return (
    <>
      <form className="name-form" onSubmit={submit}>
        <label className="visually-hidden" htmlFor="person-name">{words.label}</label>
        <input id="person-name" name="name" defaultValue={current ?? ""} autoFocus autoComplete="off" maxLength={60}
          enterKeyHint="done" />
        <button type="submit" className="tap solid" disabled={pending}>{words.save}</button>
        <button type="button" className="tap" onClick={() => setEditing(false)}>{words.cancel}</button>
      </form>
      <p className="status" role="status">{status}</p>
    </>
  );
}
