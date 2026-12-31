import { useCallback, useEffect, useState } from "react";
import axios from "axios";
import { ListChecks, Pencil, Trash2 } from "lucide-react";
import { useAuth } from "../authContext";
import { dueLabel, officeDay } from "../office";

const url = "/api/todo";
const blank = { title: "", priority: "medium", due_date: "" };

export default function HODToDoList() {
  const { token } = useAuth();
  const [tasks, setTasks] = useState(null);
  const [form, setForm] = useState(blank);
  const [editId, setEditId] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [today, setToday] = useState(officeDay);
  const load = useCallback(async () => {
    try {
      const { data } = await axios.get(url, { headers: { Authorization: "Bearer " + token } });
      setTasks(data);
      setError("");
    } catch {
      setError("Unable to load tasks.");
    }
  }, [token]);
  useEffect(() => {
    load();
    const tick = setInterval(() => setToday(officeDay()), 60000);
    return () => clearInterval(tick);
  }, [load]);

  function reset() {
    setForm(blank);
    setEditId(null);
  }
  async function change(method, id, data, resetEditor = false) {
    if (busy) return;
    setBusy(true);
    try {
      await axios({ method, url: id ? url + "/" + id : url, data, headers: { Authorization: "Bearer " + token } });
      if (resetEditor) reset();
      await load();
    } catch {
      setError("Could not save the task change. Please retry.");
    } finally {
      setBusy(false);
    }
  }
  const rows = [...(tasks || [])].sort((a, b) => Number(a.is_completed) - Number(b.is_completed)
    || (a.due_date || "9999").localeCompare(b.due_date || "9999"));
  const due = rows.filter(t => !t.is_completed && t.due_date && t.due_date <= today).length;
  return (
    <section className="neu-raised p-5 space-y-4">
      <h3 className="flex gap-2 items-center font-bold"><ListChecks size={20}/> Tasks & reminders
        {due > 0 && <span className="ml-auto text-sm text-amber-700 dark:text-amber-300">{due} due or overdue</span>}
      </h3>
      <form onSubmit={event => {
        event.preventDefault();
        if (form.title.trim()) change(editId ? "put" : "post", editId, form, true);
      }} className="space-y-2">
        <input required maxLength={255} value={form.title} aria-label="Task title"
          onChange={e => setForm({...form, title: e.target.value})} placeholder="Add a reminder"
          className="p-3 border dark:border-slate-600 rounded-xl w-full text-sm bg-transparent"/>
        <div className="flex flex-wrap gap-2 text-sm">
          <input type="date" aria-label="Due date" value={form.due_date}
            onChange={e => setForm({...form, due_date: e.target.value})}
            className="border rounded-lg p-2 dark:border-slate-600 bg-transparent"/>
          <select aria-label="Priority" className="rounded-lg border p-2 dark:border-slate-600 dark:bg-slate-800"
            value={form.priority} onChange={e => setForm({...form, priority: e.target.value})}>
            {["low", "medium", "high"].map(level => <option key={level} value={level}>{level} priority</option>)}
          </select>
          {editId && <button type="button" onClick={reset}>Cancel</button>}
          <button disabled={busy || !form.title.trim()} className="ml-auto rounded-lg bg-indigo-600 text-white font-semibold px-4 py-2 disabled:opacity-60">
            {editId ? "Save" : "Add"}
          </button>
        </div>
      </form>
      {error && <p role="alert">{error} <button className="underline" onClick={load}>Reload</button></p>}
      {tasks && !rows.length && <p className="text-sm text-slate-500">No tasks yet.</p>}
      <ul className="max-h-60 overflow-y-auto divide-y divide-slate-200 dark:divide-slate-700">
        {rows.map(t => <li key={t.task_id} className="flex items-center gap-3 py-3">
          <input type="checkbox" aria-label={"Complete " + t.title} checked={t.is_completed} disabled={busy}
            onChange={e => change("put", t.task_id, { is_completed: e.target.checked })}
            className="w-4 h-4 shrink-0 accent-indigo-600"/>
          <div className="min-w-0 flex-1">
            <p className={"break-words text-sm font-medium " + (t.is_completed ? "line-through opacity-60" : "")}>{t.title}</p>
            <p className={"text-xs mt-1 capitalize " + (!t.is_completed && t.due_date && t.due_date <= today ?
              "text-amber-700 dark:text-amber-300" : "text-slate-500 dark:text-slate-400")}>
              {dueLabel(t, today)} · {t.priority}
            </p>
          </div>
          <button aria-label="Edit task" disabled={busy} onClick={() => {
            setForm({title: t.title, priority: t.priority, due_date: t.due_date || ""});
            setEditId(t.task_id);
          }}><Pencil size={16}/></button>
          <button disabled={busy} aria-label="Delete task" className="text-rose-500" onClick={() => {
            if (window.confirm("Delete this task?")) change("delete", t.task_id, undefined, t.task_id === editId);
          }}><Trash2 size={16}/></button>
        </li>)}
      </ul>
    </section>
  );
}
