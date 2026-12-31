import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import axios from "axios";
import { useAuth } from "./authContext";

export function useProctorData(path) {
  const { token } = useAuth();
  const api = useMemo(() => {
    const options = { baseURL: "/api/proctor", timeout: 12000,
      headers: { Authorization: "Bearer " + token } };
    return {
      get: url => axios.get(url, options),
      post: (url, body) => axios.post(url, body, options),
      put: (url, body) => axios.put(url, body, options),
      patch: (url, body) => axios.patch(url, body, options),
    };
  }, [token]);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const sequence = useRef(0);

  const refresh = useCallback(async () => {
    const id = ++sequence.current;
    setError("");
    try {
      const result = await api.get(path);
      if (sequence.current !== id) return;
      setData(result.data);
      return result.data;
    } catch (err) {
      if (sequence.current !== id) return;
      setData(null);
      setError(err.response?.status === 404 ? "This record is no longer available to your account."
        : "Unable to load your records. Please try again.");
    }
  }, [path, api]);

  useEffect(() => {
    const requests = sequence;
    refresh();
    window.addEventListener("focus", refresh);
    return () => {
      ++requests.current;
      window.removeEventListener("focus", refresh);
    };
  }, [refresh]);
  return { data, error, refresh, api };
}
