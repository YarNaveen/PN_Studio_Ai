import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useMe } from "../api/useMe";
import { Notice } from "../components/ui";

type Source = "type" | "record";

const MAX_TEXT = 400;
const MAX_RECORD_S = 30;

const EXAMPLES: Record<string, string> = {
  en: "Happy birthday, my dear! We are so proud of you. Lots of love from all of us.",
  hi: "जन्मदिन की बहुत-बहुत शुभकामनाएँ! हमें तुम पर बहुत गर्व है।",
  te: "పుట్టినరోజు శుభాకాంక్షలు! మేమందరం నిన్ను చాలా ప్రేమిస్తున్నాం.",
};

export default function Talking() {
  const navigate = useNavigate();
  const { me, refresh } = useMe();
  const [names, setNames] = useState<Record<string, string>>({ en: "English" });
  const [photo, setPhoto] = useState<File | null>(null);
  const [source, setSource] = useState<Source>("type");
  const [text, setText] = useState("");
  const [language, setLanguage] = useState("en");
  const [recording, setRecording] = useState<Blob | null>(null);
  const [recSeconds, setRecSeconds] = useState(0);
  const [isRecording, setIsRecording] = useState(false);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const timer = useRef<number | null>(null);

  useEffect(() => {
    api
      .templates()
      .then((t) => setNames(t.language_names))
      .catch(() => undefined); // English still works
  }, []);
  const preview = useMemo(() => (photo ? URL.createObjectURL(photo) : null), [photo]);
  useEffect(() => () => void (preview && URL.revokeObjectURL(preview)), [preview]);
  const recordingUrl = useMemo(
    () => (recording ? URL.createObjectURL(recording) : null),
    [recording],
  );
  useEffect(() => () => void (recordingUrl && URL.revokeObjectURL(recordingUrl)), [recordingUrl]);

  const stopRecording = () => {
    recorder.current?.stop();
    if (timer.current) window.clearInterval(timer.current);
    setIsRecording(false);
  };

  const startRecording = async () => {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      const parts: Blob[] = [];
      rec.ondataavailable = (e) => parts.push(e.data);
      rec.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        setRecording(new Blob(parts, { type: rec.mimeType || "audio/webm" }));
      };
      recorder.current = rec;
      rec.start();
      setRecording(null);
      setRecSeconds(0);
      setIsRecording(true);
      timer.current = window.setInterval(() => {
        setRecSeconds((s) => {
          if (s + 1 >= MAX_RECORD_S) stopRecording();
          return s + 1;
        });
      }, 1000);
    } catch {
      setError("We couldn't use the microphone. Allow it in the browser, or type the message.");
    }
  };

  const missing = !photo
    ? "Choose a photo with one clear face."
    : source === "type" && !text.trim()
      ? "Write what the photo should say."
      : source === "record" && !recording
        ? "Record your message first."
        : !consent
          ? "Confirm the person in the photo (or their family) agrees."
          : null;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (missing) return setError(missing);
    setBusy(true);
    setError(null);
    const form = new FormData();
    form.append("photo", photo as File);
    form.append("language", language);
    form.append("consent", "true");
    if (source === "type") form.append("text", text.trim());
    else if (recording) form.append("audio", recording, "voice.webm");
    try {
      const job = await api.createTalking(form);
      refresh();
      navigate(`/jobs/${job.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  const languages = Object.keys(names).filter((code) => !code.includes("+") && code !== "both");

  return (
    <form onSubmit={submit} className="pt-6">
      <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight">Talking photo</h1>
      <p className="mt-2 text-lg text-ink/75">
        Choose a photo and a message. The person in the photo says it, in their own face.
      </p>

      <div className="mt-8 grid gap-6 lg:grid-cols-[1fr_320px]">
        <div className="glass rounded-2xl p-5 sm:p-6">
          <div className="flex flex-wrap items-center gap-4">
            <label className="cursor-pointer rounded-xl border-2 border-dashed border-mist px-5 py-4 hover:border-peacock focus-within:border-peacock">
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="sr-only"
                onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
              />
              {photo ? "Change photo" : "Choose a photo"}
              <span className="block text-sm text-slate">One face, looking at the camera</span>
            </label>
            {preview && (
              <img src={preview} alt="Chosen photo" className="h-28 w-28 rounded-xl object-cover" />
            )}
          </div>

          <div role="tablist" className="mt-6 inline-flex rounded-full bg-white/8 p-1">
            {(
              [
                ["type", "Type a message"],
                ["record", "Record my voice"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={source === id}
                onClick={() => setSource(id)}
                className={`rounded-full px-4 py-1.5 text-sm font-medium ${source === id ? "bg-peacock text-paper" : "text-ink/80"}`}
              >
                {label}
              </button>
            ))}
          </div>

          {source === "type" ? (
            <div className="mt-4 grid gap-3">
              <label className="grid gap-1">
                <span className="font-bold">Voice language</span>
                <select
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                  className="w-fit rounded-lg bg-black/30 px-3 py-2"
                >
                  {languages.map((code) => (
                    <option key={code} value={code}>
                      {names[code]}
                    </option>
                  ))}
                </select>
              </label>
              <label className="grid gap-1">
                <span className="font-bold">Message</span>
                <textarea
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  maxLength={MAX_TEXT}
                  rows={4}
                  placeholder={EXAMPLES[language] ?? EXAMPLES.en}
                  className="rounded-lg bg-black/30 px-3 py-2 text-lg placeholder:text-slate/60"
                />
                <span className="text-right text-xs text-slate">
                  {text.length}/{MAX_TEXT}
                </span>
              </label>
            </div>
          ) : (
            <div className="mt-4 flex flex-wrap items-center gap-4">
              <button
                type="button"
                onClick={isRecording ? stopRecording : startRecording}
                className={`rounded-full px-5 py-2 font-bold text-paper ${isRecording ? "bg-red-500" : "bg-marigold"}`}
              >
                {isRecording
                  ? `Stop (${recSeconds}s)`
                  : recording
                    ? "Record again"
                    : "Start recording"}
              </button>
              {recordingUrl && !isRecording && <audio controls src={recordingUrl} />}
              <span className="text-sm text-slate">Up to {MAX_RECORD_S} seconds.</span>
            </div>
          )}

          <label className="mt-6 flex items-start gap-2 text-sm">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
              className="mt-0.5 h-4 w-4 accent-peacock"
            />
            The person in this photo (or their family) agrees to this. Only the lips, eyes and head
            move. If the face changes, you get the photo with the voice instead.
          </label>
        </div>

        <aside className="glass h-fit rounded-2xl p-5 lg:sticky lg:top-6">
          <h2 className="font-bold">Your talking photo</h2>
          <dl className="mt-3 grid grid-cols-2 gap-y-1 text-sm">
            <dt className="text-slate">Voice</dt>
            <dd>{source === "record" ? "Your recording" : (names[language] ?? language)}</dd>
            <dt className="text-slate">Ready in</dt>
            <dd>about 8–10 min</dd>
            <dt className="text-slate">Cost</dt>
            <dd>{me?.logged_in ? "10 credits" : "Free (test mode)"}</dd>
          </dl>
          {error && (
            <div className="mt-4">
              <Notice tone="error">{error}</Notice>
            </div>
          )}
          <button
            type="submit"
            disabled={busy}
            className="mt-5 w-full rounded-full bg-peacock py-3 text-lg font-bold text-paper hover:bg-peacock-dark disabled:opacity-60"
          >
            {busy ? "Sending…" : "Make it talk"}
          </button>
          <p className="mt-3 text-xs text-slate">
            Made on our own GPU with the open-source SadTalker model. Marked as AI-generated.
          </p>
        </aside>
      </div>
    </form>
  );
}
