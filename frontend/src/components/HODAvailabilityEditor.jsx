import { useCallback, useEffect, useState } from "react";
import axios from "axios";
import { Radio, Save } from "lucide-react";
import { useAuth } from "../authContext";
import { displayTime, officeInput, officeInstant } from "../office";

const url = "/api/hod/availability";

function draft(data) {
  return {
    is_available: data.is_available,
    status_message: data.status_message || "",
    estimated_return_time: officeInput(data.estimated_return_time),
  };
}

export default function HODAvailabilityEditor() {
  const { token } = useAuth();
  const [saved, setSaved] = useState(null);
  const [form, setForm] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const { data } = await axios.get(url, { headers: { Authorization: "Bearer " + token } });
      setSaved(data);
      setForm(draft(data));
    } catch {
      setError("Office status could not be loaded.");
    }
  }, [token]);
  useEffect(() => { load(); }, [load]);

  function change(fields) {
    setForm({ ...form, ...fields });
    setNotice("");
    setError("");
  }
  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await axios.put(url, {
        ...form,
        estimated_return_time: form.is_available ? null : officeInstant(form.estimated_return_time),
      }, { headers: { Authorization: "Bearer " + token } });
      setSaved(data);
      setForm(draft(data));
      setNotice("Availability saved.");
    } catch (err) {
      setError(err.response?.data?.detail || "Status could not be saved. Please retry.");
    } finally {
      setBusy(false);
    }
  }

  if (!form) return <div className="p-5 neu-raised">{error || "Loading availability…"}
    {error && <button onClick={load} className="ml-2 underline">Retry</button>}</div>;
  return (
    <form onSubmit={save} className="academic-status-card rounded-3xl p-6 text-white">
      <div className="flex justify-between gap-4 items-start">
        <div>
          <h3 className="text-indigo-100 flex items-center gap-2 text-sm"><Radio size={17}/> Office availability</h3>
          <p className="mt-1 text-2xl font-bold">{saved.is_available ? "Available" : "Unavailable"}</p>
        </div>
        <span className="text-xs text-indigo-100 text-right">Last saved<br/>{displayTime(saved.last_updated)}</span>
      </div>
      <fieldset disabled={busy} className="space-y-4 mt-4">
        <div className="flex rounded-xl bg-black/20 p-1 gap-1">
          {[true, false].map(value => (
            <button type="button" key={String(value)} aria-pressed={form.is_available === value}
              onClick={() => change({ is_available: value })}
              className={"flex-1 py-2 rounded-lg text-sm font-semibold " +
                (form.is_available === value ? "bg-white text-indigo-900" : "text-indigo-100 hover:bg-white/10")}>
              {value ? "Available" : "Unavailable"}
            </button>
          ))}
        </div>
        <label className="block text-sm">Public message
          <textarea maxLength={255} rows={2} placeholder="Optional message for visitors"
            value={form.status_message} onChange={e => change({status_message: e.target.value})}
            className="block w-full mt-1 p-3 rounded-lg bg-white/10 border border-white/20 placeholder:text-indigo-200"/>
        </label>
        {!form.is_available && <label className="block text-sm">Expected return · IST (optional)
          <input type="datetime-local" value={form.estimated_return_time} min={officeInput(Date.now())}
            onChange={e => change({estimated_return_time: e.target.value})}
            className="block mt-1 w-full p-2.5 bg-white/10 border border-white/20 rounded-lg [color-scheme:dark]"/>
        </label>}
        <div className="flex items-center justify-between gap-4 flex-wrap">
          <p role="status" className={error ? "text-sm text-amber-200" : "text-sm text-cyan-200"}>{error || notice}</p>
          <button className="flex gap-2 items-center bg-cyan-300 hover:bg-cyan-200 text-indigo-950 text-sm rounded-lg font-bold py-2.5 px-4">
            <Save size={15}/>{busy ? "Saving…" : "Save status"}
          </button>
        </div>
      </fieldset>
    </form>
  );
}
