package main

import (
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

//go:embed static
var staticFS embed.FS

type Item struct {
	ID    int64     `json:"id"`
	Name  string    `json:"name"`
	Done  bool      `json:"done"`
	Added time.Time `json:"added"`
}

type HistEntry struct {
	Name  string    `json:"name"`
	Count int       `json:"count"`
	Last  time.Time `json:"last"`
}

type data struct {
	NextID  int64                 `json:"next_id"`
	Items   []Item                `json:"items"`
	History map[string]*HistEntry `json:"history"` // key: lowercase name
}

type Store struct {
	mu   sync.Mutex
	path string
	d    data
	subs map[chan struct{}]struct{}
}

func NewStore(path string) (*Store, error) {
	s := &Store{path: path, subs: map[chan struct{}]struct{}{}}
	s.d.History = map[string]*HistEntry{}
	b, err := os.ReadFile(path)
	if err == nil {
		if err := json.Unmarshal(b, &s.d); err != nil {
			return nil, fmt.Errorf("parse %s: %w", path, err)
		}
		if s.d.History == nil {
			s.d.History = map[string]*HistEntry{}
		}
	} else if !os.IsNotExist(err) {
		return nil, err
	}
	return s, nil
}

// save must be called with mu held.
func (s *Store) save() {
	b, _ := json.MarshalIndent(&s.d, "", " ")
	tmp := s.path + ".tmp"
	if err := os.WriteFile(tmp, b, 0o644); err != nil {
		log.Printf("save: %v", err)
		return
	}
	if err := os.Rename(tmp, s.path); err != nil {
		log.Printf("save: %v", err)
	}
}

// changed must be called with mu held, after mutating.
func (s *Store) changed() {
	s.save()
	for ch := range s.subs {
		select {
		case ch <- struct{}{}:
		default:
		}
	}
}

func (s *Store) List() []Item {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.listLocked()
}

func (s *Store) listLocked() []Item {
	out := make([]Item, len(s.d.Items))
	copy(out, s.d.Items)
	return out
}

func (s *Store) Add(name string) (Item, bool) {
	name = strings.Join(strings.Fields(name), " ")
	if name == "" || len(name) > 200 {
		return Item{}, false
	}
	key := strings.ToLower(name)
	s.mu.Lock()
	defer s.mu.Unlock()
	// Re-adding an item already on the list just un-checks it.
	for i := range s.d.Items {
		if strings.ToLower(s.d.Items[i].Name) == key {
			s.d.Items[i].Done = false
			s.changed()
			return s.d.Items[i], true
		}
	}
	s.d.NextID++
	it := Item{ID: s.d.NextID, Name: name, Added: time.Now().UTC()}
	s.d.Items = append(s.d.Items, it)
	h := s.d.History[key]
	if h == nil {
		h = &HistEntry{}
		s.d.History[key] = h
	}
	h.Name, h.Last = name, it.Added // keep most recent capitalisation
	h.Count++
	s.changed()
	return it, true
}

func (s *Store) SetDone(id int64, done bool) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	for i := range s.d.Items {
		if s.d.Items[i].ID == id {
			s.d.Items[i].Done = done
			s.changed()
			return true
		}
	}
	return false
}

func (s *Store) Delete(id int64) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	for i := range s.d.Items {
		if s.d.Items[i].ID == id {
			s.d.Items = append(s.d.Items[:i], s.d.Items[i+1:]...)
			s.changed()
			return true
		}
	}
	return false
}

func (s *Store) ClearDone() {
	s.mu.Lock()
	defer s.mu.Unlock()
	kept := s.d.Items[:0]
	for _, it := range s.d.Items {
		if !it.Done {
			kept = append(kept, it)
		}
	}
	s.d.Items = kept
	s.changed()
}

func (s *Store) Suggest(q string, limit int) []string {
	q = strings.ToLower(strings.TrimSpace(q))
	s.mu.Lock()
	defer s.mu.Unlock()
	onList := map[string]bool{}
	for _, it := range s.d.Items {
		onList[strings.ToLower(it.Name)] = true
	}
	type cand struct {
		h      *HistEntry
		prefix bool
	}
	var cands []cand
	for key, h := range s.d.History {
		if onList[key] {
			continue
		}
		switch {
		case q == "":
			cands = append(cands, cand{h, true})
		case strings.HasPrefix(key, q):
			cands = append(cands, cand{h, true})
		case strings.Contains(key, q):
			cands = append(cands, cand{h, false})
		}
	}
	sort.Slice(cands, func(i, j int) bool {
		a, b := cands[i], cands[j]
		if a.prefix != b.prefix {
			return a.prefix
		}
		if a.h.Count != b.h.Count {
			return a.h.Count > b.h.Count
		}
		return a.h.Last.After(b.h.Last)
	})
	out := []string{}
	for _, c := range cands {
		if len(out) >= limit {
			break
		}
		out = append(out, c.h.Name)
	}
	return out
}

func (s *Store) subscribe() chan struct{} {
	ch := make(chan struct{}, 1)
	s.mu.Lock()
	s.subs[ch] = struct{}{}
	s.mu.Unlock()
	return ch
}

func (s *Store) unsubscribe(ch chan struct{}) {
	s.mu.Lock()
	delete(s.subs, ch)
	s.mu.Unlock()
}

func writeJSON(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(v)
}

func env(k, def string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return def
}

func main() {
	port := env("PORT", "8080")
	configDir := env("CONFIG_DIR", "/config")
	if err := os.MkdirAll(configDir, 0o755); err != nil {
		log.Fatalf("config dir: %v", err)
	}
	store, err := NewStore(filepath.Join(configDir, "shopping.json"))
	if err != nil {
		log.Fatal(err)
	}

	mux := http.NewServeMux()
	sub, _ := fs.Sub(staticFS, "static")
	mux.Handle("GET /", http.FileServer(http.FS(sub)))
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("ok")) })

	mux.HandleFunc("GET /api/items", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, store.List())
	})
	mux.HandleFunc("POST /api/items", func(w http.ResponseWriter, r *http.Request) {
		var body struct{ Name string }
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&body) != nil {
			http.Error(w, "bad json", http.StatusBadRequest)
			return
		}
		it, ok := store.Add(body.Name)
		if !ok {
			http.Error(w, "invalid name", http.StatusBadRequest)
			return
		}
		writeJSON(w, it)
	})
	mux.HandleFunc("PATCH /api/items/{id}", func(w http.ResponseWriter, r *http.Request) {
		var id int64
		fmt.Sscan(r.PathValue("id"), &id)
		var body struct{ Done bool }
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&body) != nil {
			http.Error(w, "bad json", http.StatusBadRequest)
			return
		}
		if !store.SetDone(id, body.Done) {
			http.NotFound(w, r)
			return
		}
		w.WriteHeader(http.StatusNoContent)
	})
	mux.HandleFunc("DELETE /api/items/{id}", func(w http.ResponseWriter, r *http.Request) {
		var id int64
		fmt.Sscan(r.PathValue("id"), &id)
		if !store.Delete(id) {
			http.NotFound(w, r)
			return
		}
		w.WriteHeader(http.StatusNoContent)
	})
	mux.HandleFunc("POST /api/clear-done", func(w http.ResponseWriter, r *http.Request) {
		store.ClearDone()
		w.WriteHeader(http.StatusNoContent)
	})
	mux.HandleFunc("GET /api/suggest", func(w http.ResponseWriter, r *http.Request) {
		limit := 8
		if n, err := strconv.Atoi(r.URL.Query().Get("limit")); err == nil && n > 0 && n <= 20 {
			limit = n
		}
		writeJSON(w, store.Suggest(r.URL.Query().Get("q"), limit))
	})

	// Server-sent events: pushes the full list whenever anything changes.
	mux.HandleFunc("GET /api/events", func(w http.ResponseWriter, r *http.Request) {
		fl, ok := w.(http.Flusher)
		if !ok {
			http.Error(w, "streaming unsupported", http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "text/event-stream")
		w.Header().Set("Cache-Control", "no-cache")
		w.Header().Set("X-Accel-Buffering", "no")
		ch := store.subscribe()
		defer store.unsubscribe(ch)
		send := func() {
			b, _ := json.Marshal(store.List())
			fmt.Fprintf(w, "data: %s\n\n", b)
			fl.Flush()
		}
		send()
		ping := time.NewTicker(25 * time.Second)
		defer ping.Stop()
		for {
			select {
			case <-r.Context().Done():
				return
			case <-ch:
				send()
			case <-ping.C:
				fmt.Fprint(w, ": ping\n\n")
				fl.Flush()
			}
		}
	})

	srv := &http.Server{Addr: ":" + port, Handler: mux, ReadHeaderTimeout: 10 * time.Second}
	log.Printf("listening on :%s (data: %s)", port, configDir)
	log.Fatal(srv.ListenAndServe())
}
