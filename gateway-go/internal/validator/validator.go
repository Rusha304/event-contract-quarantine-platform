package validator

import (
	"encoding/json"
	"fmt"
	"strings"
	"sync"

	"github.com/santhosh-tekuri/jsonschema/v5"
)

type SchemaEntry struct {
	ContractVersionID string
	EventType         string
	Version           string
	Compiled          *jsonschema.Schema
}

type ValidationError struct {
	Path    string `json:"path"`
	Message string `json:"message"`
}

type Result struct {
	Valid             bool              `json:"valid"`
	Errors           []ValidationError `json:"errors,omitempty"`
	ContractVersionID string           `json:"contract_version_id,omitempty"`
	SchemaFound      bool              `json:"schema_found"`
}

type Validator struct {
	mu      sync.RWMutex
	schemas map[string]SchemaEntry // key: "event_type::version"
}

func New() *Validator {
	return &Validator{
		schemas: make(map[string]SchemaEntry),
	}
}

func schemaKey(eventType, version string) string {
	return eventType + "::" + version
}

func (v *Validator) LoadSchemas(entries []SchemaInput) error {
	compiler := jsonschema.NewCompiler()
	compiler.Draft = jsonschema.Draft2020
	compiler.AssertFormat = true

	newMap := make(map[string]SchemaEntry, len(entries))
	for _, e := range entries {
		uri := fmt.Sprintf("schema://%s/%s", e.EventType, e.Version)
		if err := compiler.AddResource(uri, strings.NewReader(string(e.SchemaJSON))); err != nil {
			return fmt.Errorf("add resource %s: %w", uri, err)
		}
		compiled, err := compiler.Compile(uri)
		if err != nil {
			return fmt.Errorf("compile %s: %w", uri, err)
		}
		key := schemaKey(e.EventType, e.Version)
		newMap[key] = SchemaEntry{
			ContractVersionID: e.ContractVersionID,
			EventType:         e.EventType,
			Version:           e.Version,
			Compiled:          compiled,
		}
	}

	v.mu.Lock()
	v.schemas = newMap
	v.mu.Unlock()
	return nil
}

type SchemaInput struct {
	ContractVersionID string
	EventType         string
	Version           string
	SchemaJSON        json.RawMessage
}

func (v *Validator) Validate(eventType, version string, payload any) Result {
	v.mu.RLock()
	entry, ok := v.schemas[schemaKey(eventType, version)]
	v.mu.RUnlock()

	if !ok {
		return Result{
			Valid:       false,
			SchemaFound: false,
			Errors: []ValidationError{{
				Path:    "/",
				Message: fmt.Sprintf("no active schema found for event_type=%q version=%q", eventType, version),
			}},
		}
	}

	normalized, nerr := normalizePayload(payload)
	if nerr != nil {
		return Result{
			Valid:       false,
			SchemaFound: true,
			ContractVersionID: entry.ContractVersionID,
			Errors: []ValidationError{{Path: "/", Message: nerr.Error()}},
		}
	}

	err := entry.Compiled.Validate(normalized)
	if err == nil {
		return Result{
			Valid:             true,
			SchemaFound:       true,
			ContractVersionID: entry.ContractVersionID,
		}
	}

	var valErrors []ValidationError
	if ve, ok := err.(*jsonschema.ValidationError); ok {
		extractErrors(ve, &valErrors)
	} else {
		valErrors = append(valErrors, ValidationError{
			Path:    "/",
			Message: err.Error(),
		})
	}

	return Result{
		Valid:             false,
		SchemaFound:       true,
		ContractVersionID: entry.ContractVersionID,
		Errors:            valErrors,
	}
}

func extractErrors(ve *jsonschema.ValidationError, out *[]ValidationError) {
	if len(ve.Causes) == 0 {
		path := ve.InstanceLocation
		if path == "" {
			path = "/"
		}
		*out = append(*out, ValidationError{
			Path:    path,
			Message: ve.Message,
		})
		return
	}
	for _, cause := range ve.Causes {
		extractErrors(cause, out)
	}
}

func normalizePayload(payload any) (any, error) {
	b, err := json.Marshal(payload)
	if err != nil {
		return nil, fmt.Errorf("marshal payload: %w", err)
	}
	var out any
	if err := json.Unmarshal(b, &out); err != nil {
		return nil, fmt.Errorf("unmarshal payload: %w", err)
	}
	return out, nil
}

func (v *Validator) SchemaCount() int {
	v.mu.RLock()
	defer v.mu.RUnlock()
	return len(v.schemas)
}
