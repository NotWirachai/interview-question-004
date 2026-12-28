"""Run the same HTTP contract against both backends; inspect committed database rows."""
import base64, json, sqlite3, sys, urllib.request, urllib.error

root, db = sys.argv[1:3]
image = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jJ1sAAAAASUVORK5CYII="
payload = {"firstName":"Example","lastName":"Tester","email":"tester@example.com",
           "phone":"0812345678","birthDay":"29/02/2000","occupation":"Engineer",
           "sex":"Female","profileBase64":image}
count = 0
def request(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(root+path, data=data, method=method, headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            return res.status, json.load(res)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try: return e.code, json.loads(raw)
        except ValueError: return e.code, {}
def check(condition, name):
    global count
    assert condition, name
    count += 1
    print("PASS", name, flush=True)
check(request("GET","/api/health")[0]==200,"health")
status, occupations = request("GET","/api/occupations")
check(status==200 and "Engineer" in occupations, "mock occupation list")
with sqlite3.connect(db) as conn:
    original = conn.execute("select count(*) from profiles").fetchone()[0]
for field in payload:
    bad = {**payload,field:""}
    status, response = request("POST","/api/profiles",bad)
    check(status==400 and field in response.get("errors",{}), "required "+field)
for field, value in [("email","bad"),("phone","123"),("phone","not-phone"),("birthDay","2020-01-01"),
                     ("birthDay","31/04/2000"),("birthDay","29/02/2001"),("birthDay","01/01/9999"),
                     ("occupation","unknown"),("sex","unknown"),("profileBase64","***"),
                     ("profileBase64",base64.b64encode(b"not image").decode()),
                     ("profileBase64",base64.b64encode(b"\x89PNG\r\n\x1a\n"+b"x"*(2*1024*1024)).decode())]:
    status, response = request("POST","/api/profiles",{**payload,field:value})
    check(status==400 and field in response.get("errors",{}),f"reject invalid {field} ({str(value)[:24]})")
with sqlite3.connect(db) as conn:
    check(conn.execute("select count(*) from profiles").fetchone()[0]==original, "invalid requests do not insert")
status, result = request("POST","/api/profiles",payload)
check(status==201 and result["message"]=="save data success" and result["id"]>0,"save DB-generated ID")
with sqlite3.connect(db) as conn:
    row = conn.execute("select birth_date, profile_base64, phone, email from profiles where id=?", (result["id"],)).fetchone()
    check(row==("2000-02-29",image,payload["phone"],payload["email"]), "persist ISO date, Base64, phone and email")
status, result2 = request("POST","/api/profiles", {**payload,"firstName":"O'Example","phone":"+66123456789"})
check(status==201 and result2["id"]>result["id"], "unique database ID; parameterized text")
print(f"{count}/{count} API checks passed")
