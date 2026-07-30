package health

import (
	"context"
	"encoding/json"
	"fmt"
	"log/slog"
	"net/http"
	"sync/atomic"
	"time"
)

type Checker interface {
	Ping(ctx context.Context) error
}

type Server struct {
	port     int
	pgCheck  Checker
	kfkCheck Checker
	logger   *slog.Logger
	ready    atomic.Bool
	server   *http.Server
}

func NewServer(port int, pg Checker, kafka Checker, logger *slog.Logger) *Server {
	s := &Server{
		port:     port,
		pgCheck:  pg,
		kfkCheck: kafka,
		logger:   logger,
	}
	mux := http.NewServeMux()
	mux.HandleFunc("/healthz", s.handleLiveness)
	mux.HandleFunc("/readyz", s.handleReadiness)
	s.server = &http.Server{
		Addr:         fmt.Sprintf(":%d", port),
		Handler:      mux,
		ReadTimeout:  5 * time.Second,
		WriteTimeout: 5 * time.Second,
	}
	return s
}

func (s *Server) SetReady(v bool) {
	s.ready.Store(v)
}

func (s *Server) ListenAndServe() error {
	s.logger.Info("health server starting", "port", s.port)
	return s.server.ListenAndServe()
}

func (s *Server) Shutdown(ctx context.Context) error {
	return s.server.Shutdown(ctx)
}

func (s *Server) handleLiveness(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	json.NewEncoder(w).Encode(map[string]string{"status": "alive"})
}

func (s *Server) handleReadiness(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 3*time.Second)
	defer cancel()

	checks := map[string]string{}
	allOK := true

	if err := s.pgCheck.Ping(ctx); err != nil {
		checks["postgres"] = err.Error()
		allOK = false
	} else {
		checks["postgres"] = "ok"
	}

	if err := s.kfkCheck.Ping(ctx); err != nil {
		checks["kafka"] = err.Error()
		allOK = false
	} else {
		checks["kafka"] = "ok"
	}

	w.Header().Set("Content-Type", "application/json")
	if allOK {
		checks["status"] = "ready"
		w.WriteHeader(http.StatusOK)
	} else {
		checks["status"] = "not_ready"
		w.WriteHeader(http.StatusServiceUnavailable)
	}
	json.NewEncoder(w).Encode(checks)
}
