import { useEffect, useState } from "react";
import { useLocation, useSearchParams } from "react-router-dom";
import { Calendar, dateFnsLocalizer } from "react-big-calendar";
import { format, parse, startOfWeek, getDay } from "date-fns";
import { enUS } from "date-fns/locale";
import "react-big-calendar/lib/css/react-big-calendar.css";
import { CalendarDays, List, RefreshCw, Search } from "lucide-react";
import { displayTime, isOpen, meetingOrder, officeInput, queueOrder } from "../office";
import { useVisits } from "../visits";
import { VisitCard } from "./HODAppointments";

const localizer = dateFnsLocalizer({ format, parse, startOfWeek, getDay, locales: { "en-US": enUS } });
const officeDate = instant => new Date(officeInput(instant));
const closed = ["Completed", "Rejected", "Cancelled"];
const colors = { Approved: "#0f766e", Scheduled: "#4f46e5", Completed: "#15803d",
  Cancelled: "#64748b", Rejected: "#be123c", Pending: "#b45309" };

export default function Appointments({ history = false }) {
  const location = useLocation();
  // A bell selection should reveal the ticket even from a filtered calendar.
  return <VisitList key={location.key} history={history}/>;
}

function VisitList({ history }) {
  const { visits, loading, error, refresh, lastSync } = useVisits();
  const [params, setParams] = useSearchParams();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("All");
  const [calendar, setCalendar] = useState(false);
  const [date, setDate] = useState(() => officeDate(Date.now()));
  const [view, setView] = useState("month");
  const selected = params.get("visit");
  const waiting = visits.filter(v => v.state === "Pending").sort(queueOrder);
  const positions = new Map(waiting.map((v, i) => [v.visit_id, i + 1]));
  const search = query.trim().toLowerCase().replace(/^#/, "");
  const now = Date.now();
  const rows = visits.filter(v => {
    if (history && isOpen(v)) return false;
    if (filter === "Upcoming" || filter === "Past start") {
      if (v.state !== "Scheduled" || !v.scheduled_time) return false;
      if ((new Date(v.scheduled_time) > now) !== (filter === "Upcoming")) return false;
    } else if (filter !== "All" && filter !== v.state) return false;
    return [v.visit_id, v.student_name, v.related_student_roll, v.visitor_name, v.purpose]
      .some(value => String(value ?? "").toLowerCase().includes(search));
  }).sort((a, b) => {
    if (history) return new Date(b.end_time || b.check_in_time) - new Date(a.end_time || a.check_in_time);
    if (filter === "Pending") return queueOrder(a, b);
    if (["Upcoming", "Scheduled", "Approved"].includes(filter)) return meetingOrder(a, b);
    return new Date(b.scheduled_time || b.check_in_time) - new Date(a.scheduled_time || a.check_in_time);
  });

  const events = rows.map(v => {
    const time = new Date(v.scheduled_time || v.check_in_time).getTime();
    return {
      title: "#" + v.visit_id + " · " + v.visitor_name + " · " + v.state,
      start: officeDate(time), end: officeDate(time + 30 * 60000), resource: v,
    };
  });
  useEffect(() => {
    if (selected && !loading && !calendar) {
      document.getElementById("visit-" + selected)?.scrollIntoView({ block: "center" });
    }
  }, [selected, loading, calendar]);

  return (
    <section className="space-y-5 p-1">
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-2xl font-bold">{history ? "Closed visits" : "Office appointments"}</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            {lastSync ? "Updated " + displayTime(lastSync) : "India Standard Time"} · {rows.length} {rows.length === 1 ? "visit" : "visits"}
          </p>
        </div>
        <div className="flex items-center gap-2 text-sm">
          <button onClick={refresh} className="p-2" aria-label="Refresh visits"><RefreshCw size={17}/></button>
          {!history && [false, true].map(mode => (
            <button key={String(mode)} aria-pressed={calendar === mode} onClick={() => setCalendar(mode)}
              className={"rounded-lg flex items-center gap-2 py-2 px-3 " + (mode === calendar ? "bg-indigo-600 text-white" : "")}>
              {mode ? <CalendarDays size={16}/> : <List size={16}/>}{mode ? "Calendar" : "List"}
            </button>
          ))}
        </div>
      </div>
      <div className="flex flex-wrap gap-3 items-center">
        <label className="inline-flex flex-1 items-center gap-3 px-4 py-3 rounded-xl bg-white dark:bg-slate-800">
          <Search size={18} className="text-slate-400"/>
          <input className="w-full min-w-40 text-sm bg-transparent" type="search" value={query} onChange={e => setQuery(e.target.value)}
            aria-label="Search visits" placeholder="Ticket, visitor, student, roll number or purpose"/>
        </label>
        <select aria-label="Filter by status" value={filter} onChange={e => setFilter(e.target.value)}
          className="min-w-40 px-4 py-3 bg-white dark:bg-slate-800 rounded-xl text-sm font-semibold">
          {(history ? ["All", ...closed] : ["All", "Pending", "Approved", "Scheduled", "Upcoming", "Past start", ...closed])
            .map(item => <option key={item} value={item}>{item === "All" ? "All statuses" : item}</option>)}
        </select>
      </div>
      {loading ? <p>Loading appointments…</p> : calendar ? (
        <div className="bg-white text-slate-800 rounded-xl p-4 overflow-x-auto">
          <p className="mb-3 text-xs">Times in IST. Unscheduled visits appear at check-in. Select an entry for details.</p>
          <Calendar localizer={localizer} date={date} onNavigate={setDate} view={view} onView={setView}
            views={["month", "week", "day", "agenda"]} events={events} getNow={() => officeDate(Date.now())}
            style={{ height: 640, minWidth: 650 }} popup
            eventPropGetter={event => ({ style: { backgroundColor: colors[event.resource.state] } })}
            onSelectEvent={event => setParams({ visit: event.resource.visit_id })}/>
        </div>
      ) : rows.length ? (
        <div className="grid md:grid-cols-2 gap-4">
          {rows.map(v => <VisitCard key={v.visit_id} visit={v} position={positions.get(v.visit_id)}
            highlight={String(v.visit_id) === selected}/>)}
        </div>
      ) : <p className="p-8 text-center">{error ? "Visits unavailable." : "No matching visits."}</p>}
    </section>
  );
}
