package main

import (
	"database/sql"
	"encoding/base64"
	"encoding/json"
	"errors"
	"io"
	"log"
	_ "modernc.org/sqlite"
	"net/http"
	"os"
	"regexp"
	"strings"
	"time"
)

const schema = `CREATE TABLE IF NOT EXISTS profiles (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 first_name TEXT NOT NULL, last_name TEXT NOT NULL,
 email TEXT NOT NULL, phone TEXT NOT NULL, birth_date TEXT NOT NULL,
 occupation TEXT NOT NULL, sex TEXT NOT NULL CHECK(sex IN ('Male','Female')),
 profile_base64 TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);`

var occupations = []string{"Software Developer", "Engineer", "Teacher", "Accountant", "Student", "Other"}
var emailRE = regexp.MustCompile(`^[^\s@]+@[^\s@]+\.[^\s@]+$`)
var phoneRE = regexp.MustCompile(`^\+?[0-9]{8,15}$`)
var dateRE = regexp.MustCompile(`^[0-9]{2}/[0-9]{2}/[0-9]{4}$`)

type Profile struct {
	FirstName     string `json:"firstName"`
	LastName      string `json:"lastName"`
	Email         string `json:"email"`
	Phone         string `json:"phone"`
	BirthDay      string `json:"birthDay"`
	Occupation    string `json:"occupation"`
	Sex           string `json:"sex"`
	ProfileBase64 string `json:"profileBase64"`
}

func validate(p *Profile) (map[string]string, string) {
	e := map[string]string{}
	p.FirstName = strings.TrimSpace(p.FirstName)
	p.LastName = strings.TrimSpace(p.LastName)
	p.Email = strings.TrimSpace(p.Email)
	p.Phone = strings.TrimSpace(p.Phone)
	if p.FirstName == "" || len([]rune(p.FirstName)) > 100 {
		e["firstName"] = "Enter a first name (1–100 characters)."
	}
	if p.LastName == "" || len([]rune(p.LastName)) > 100 {
		e["lastName"] = "Enter a last name (1–100 characters)."
	}
	if !emailRE.MatchString(p.Email) || len(p.Email) > 254 {
		e["email"] = "Enter a valid email address."
	}
	if !phoneRE.MatchString(p.Phone) {
		e["phone"] = "Enter 8–15 digits, optionally starting with +."
	}
	date, err := time.Parse("02/01/2006", p.BirthDay)
	if err != nil || !dateRE.MatchString(p.BirthDay) || date.Year() < 1 || date.After(time.Now().UTC().Truncate(24*time.Hour)) {
		e["birthDay"] = "Enter a valid past or current date (DD/MM/YYYY)."
	}
	validOcc := false
	for _, o := range occupations {
		if p.Occupation == o {
			validOcc = true
		}
	}
	if !validOcc {
		e["occupation"] = "Select an occupation."
	}
	if p.Sex != "Male" && p.Sex != "Female" {
		e["sex"] = "Select Male or Female."
	}
	b, err := base64.StdEncoding.DecodeString(p.ProfileBase64)
	if err != nil || len(b) == 0 || len(b) > 2*1024*1024 || base64.StdEncoding.EncodeToString(b) != p.ProfileBase64 {
		e["profileBase64"] = "Select a profile image up to 2 MB."
	} else {
		mime := http.DetectContentType(b)
		if mime != "image/png" && mime != "image/jpeg" && mime != "image/webp" {
			e["profileBase64"] = "Use a PNG, JPEG or WebP image."
		}
	}
	return e, date.Format("2006-01-02")
}

func writeJSON(w http.ResponseWriter, status int, payload any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(payload)
}

func routes(db *sql.DB) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /api/health", func(w http.ResponseWriter, r *http.Request) {
		if db.PingContext(r.Context()) != nil {
			writeJSON(w, 503, map[string]string{"message": "Database unavailable"})
			return
		}
		writeJSON(w, 200, map[string]string{"status": "ok", "backend": "go"})
	})
	mux.HandleFunc("GET /api/occupations", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, occupations) })
	mux.HandleFunc("POST /api/profiles", func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, 3*1024*1024)
		dec := json.NewDecoder(r.Body)
		dec.DisallowUnknownFields()
		var p Profile
		if err := dec.Decode(&p); err != nil {
			var tooLarge *http.MaxBytesError
			if errors.As(err, &tooLarge) {
				writeJSON(w, 413, map[string]string{"message": "Request too large"})
				return
			}
			writeJSON(w, 400, map[string]string{"message": "Invalid request"})
			return
		}
		if err := dec.Decode(new(any)); err != io.EOF {
			writeJSON(w, 400, map[string]string{"message": "Invalid request"})
			return
		}
		e, date := validate(&p)
		if len(e) > 0 {
			writeJSON(w, 400, map[string]any{"message": "Validation failed", "errors": e})
			return
		}
		result, err := db.ExecContext(r.Context(), `INSERT INTO profiles (first_name,last_name,email,phone,birth_date,occupation,sex,profile_base64) VALUES (?,?,?,?,?,?,?,?)`, p.FirstName, p.LastName, p.Email, p.Phone, date, p.Occupation, p.Sex, p.ProfileBase64)
		if err != nil {
			log.Printf("insert failed: %v", err)
			writeJSON(w, 500, map[string]string{"message": "Unable to save data"})
			return
		}
		id, err := result.LastInsertId()
		if err != nil {
			writeJSON(w, 500, map[string]string{"message": "Unable to get ID"})
			return
		}
		writeJSON(w, 201, map[string]any{"id": id, "message": "save data success"})
	})
	return mux
}

func main() {
	path := os.Getenv("PROFILE_DB")
	if path == "" {
		path = "profiles.db"
	}
	db, err := sql.Open("sqlite", path)
	if err != nil {
		log.Fatal(err)
	}
	defer db.Close()
	db.SetMaxOpenConns(1)
	if _, err = db.Exec("PRAGMA busy_timeout=5000; PRAGMA journal_mode=WAL; " + schema); err != nil {
		log.Fatal(err)
	}
	addr := os.Getenv("PROFILE_ADDR")
	if addr == "" {
		addr = "127.0.0.1:8081"
	}
	server := &http.Server{Addr: addr, Handler: routes(db), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second, WriteTimeout: 15 * time.Second, IdleTimeout: 60 * time.Second}
	log.Printf("Profile API (Go) on %s", addr)
	log.Fatal(server.ListenAndServe())
}
