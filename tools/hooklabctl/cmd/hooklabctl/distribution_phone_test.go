package main

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestReleaseReceiptPhoneAndLegacyProfiles(t *testing.T) {
	repo := "Mikeyphw/MikeysHookLab"
	provenance := map[string]any{"source_sha": strings.Repeat("a", 40), "source_tree": strings.Repeat("b", 40), "run_id": int64(123), "run_attempt": int64(1)}
	// checkReleaseReceipt receives provenance decoded through the same strict JSON reader as production.
	raw, err := json.Marshal(provenance)
	if err != nil {
		t.Fatal(err)
	}
	provenance, err = strictPackObject(raw)
	if err != nil {
		t.Fatal(err)
	}
	gates := map[string]any{}
	for _, gate := range releaseGates {
		gates[gate] = map[string]any{"verdict": "PASS", "job_result": "success"}
	}
	gates["functional"] = map[string]any{"verdict": "NOT_APPLICABLE", "job_result": "skipped"}
	for _, tc := range []struct {
		name    string
		profile any
		present bool
		cases   []string
		pass    bool
	}{
		{"legacy", nil, false, releaseCases, true},
		{"phone", "phone-v1", true, phoneReleaseCases, true},
		{"unmarked-phone", nil, false, phoneReleaseCases, false},
		{"unknown", "unknown", true, phoneReleaseCases, false},
		{"null", nil, true, phoneReleaseCases, false},
		{"missing", "phone-v1", true, phoneReleaseCases[1:], false},
		{"wide", "phone-v1", true, releaseCases, false},
		{"duplicate", "phone-v1", true, append(append([]string{}, phoneReleaseCases[1:]...), phoneReleaseCases[1]), false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			q := map[string]any{"schema": "hooklab.qualification.receipt.v1", "repository": repo, "source_sha": provenance["source_sha"], "source_tree": provenance["source_tree"], "run_id": "123", "run_attempt": "1", "overall": "PASS_TARGETED_HOSTED", "gates": gates, "adaptive_cases": tc.cases, "physical_device_qualified": false, "release_qualified": false, "visual_approved": false}
			if tc.present {
				q["adaptive_profile"] = tc.profile
			}
			data, e := json.Marshal(q)
			if e != nil {
				t.Fatal(e)
			}
			if got := checkReleaseReceipt(data, repo, provenance); (got == nil) != tc.pass {
				t.Fatalf("receipt result %v, want pass=%v", got, tc.pass)
			}
		})
	}
}
