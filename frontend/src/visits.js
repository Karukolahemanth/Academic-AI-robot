import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import axios from "axios";
import { isNew, queueOrder } from "./office";

export const VisitContext = createContext(null);
export const useVisits = () => useContext(VisitContext);
const api = "/api/visit_logs";

export function useOfficeFeed(token, path) {
  const [visits, setVisits] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [decision, setDecision] = useState(null);
  const [lastSync, setLastSync] = useState(null);
  const sequence = useRef(0);
  const url = path === "/hod/dashboard" ? "/?scope=active"
    : ["/hod/history", "/hod/appointments"].includes(path) ? "/" : "/queued";

  const refresh = useCallback(async () => {
    const id = ++sequence.current;
    try {
      const { data } = await axios.get(api + url, {
        headers: { Authorization: "Bearer " + token }, timeout: 8000,
      });
      if (id !== sequence.current) return;
      setVisits(data);
      setLastSync(Date.now());
      setError("");
    } catch (err) {
      if (id !== sequence.current) return;
      if ([401, 403, 503].includes(err.response?.status)) setVisits([]);
      setError(err.response?.data?.detail || "Could not refresh visits. Displayed information may be out of date.");
    } finally {
      if (id === sequence.current) setLoading(false);
    }
  }, [url, token]);

  useEffect(() => {
    const requests = sequence;
    setVisits([]);
    setDecision(null);
    setLastSync(null);
    setError("");
    setLoading(true);
    refresh();
    const timer = setInterval(refresh, 10000);
    window.addEventListener("focus", refresh);
    return () => {
      requests.current++;
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
    };
  }, [refresh]);

  async function acknowledge(ids) {
    try {
      await axios.put(api + "/acknowledge-new", { visit_ids: ids }, {
        headers: { Authorization: "Bearer " + token },
      });
      ++sequence.current;
      setVisits(rows => rows.map(v => ids.includes(v.visit_id) && isNew(v) ? { ...v, status: "Pending" } : v));
      refresh();
    } catch {
      setError("Could not acknowledge requests. Please try again.");
    }
  }

  async function saveDecision(fields) {
    const { visit, action } = decision;
    const { data } = await axios.put(api + "/" + visit.visit_id + "/update-status", {
      action_taken: action,
      expected_state: visit.state,
      expected_scheduled_time: visit.scheduled_time,
      ...fields,
    }, { headers: { Authorization: "Bearer " + token } });
    ++sequence.current;
    setVisits(rows => rows.map(v => v.visit_id === visit.visit_id ? data.visit : v));
    setDecision(null);
    refresh();
  }

  return {
    visits, error, loading, lastSync, refresh, decision, setDecision, saveDecision, acknowledge,
    newVisitors: visits.filter(isNew).sort(queueOrder),
  };
}
