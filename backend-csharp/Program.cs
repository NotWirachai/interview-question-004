using System.Globalization;
using System.Text.RegularExpressions;
using System.Text.Json.Serialization;
using Microsoft.Data.Sqlite;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(options => options.Limits.MaxRequestBodySize = 3 * 1024 * 1024);
builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow;
});
var path = Environment.GetEnvironmentVariable("PROFILE_DB") ?? "profiles.db";
var connectionString = new SqliteConnectionStringBuilder { DataSource = path, DefaultTimeout = 5 }.ToString();
var app = builder.Build();
const string schema = """
CREATE TABLE IF NOT EXISTS profiles (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 first_name TEXT NOT NULL, last_name TEXT NOT NULL,
 email TEXT NOT NULL, phone TEXT NOT NULL, birth_date TEXT NOT NULL,
 occupation TEXT NOT NULL, sex TEXT NOT NULL CHECK(sex IN ('Male','Female')),
 profile_base64 TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
""";
using (var db = new SqliteConnection(connectionString))
{
    db.Open();
    using var command = db.CreateCommand();
    command.CommandText = "PRAGMA journal_mode=WAL; " + schema;
    command.ExecuteNonQuery();
}
app.MapGet("/api/health", () =>
{
    try { using var db = new SqliteConnection(connectionString); db.Open(); return Results.Ok(new { status = "ok", backend = "csharp" }); }
    catch (SqliteException) { return Results.Json(new { message = "Database unavailable" }, statusCode: 503); }
});
app.MapGet("/api/occupations", () => ProfileRules.Occupations);
app.MapPost("/api/profiles", async (Profile input, ILogger<Program> logger, CancellationToken cancellationToken) =>
{
    var (errors, date) = ProfileRules.Validate(input);
    if (errors.Count > 0) return Results.BadRequest(new { message = "Validation failed", errors });
    try
    {
        await using var db = new SqliteConnection(connectionString);
        await db.OpenAsync(cancellationToken);
        await using var command = db.CreateCommand();
        command.CommandText = """
            INSERT INTO profiles (first_name,last_name,email,phone,birth_date,occupation,sex,profile_base64)
            VALUES ($first,$last,$email,$phone,$birth,$occupation,$sex,$profile)
            RETURNING id;
            """;
        command.Parameters.AddWithValue("$first", input.FirstName!.Trim());
        command.Parameters.AddWithValue("$last", input.LastName!.Trim());
        command.Parameters.AddWithValue("$email", input.Email!.Trim());
        command.Parameters.AddWithValue("$phone", input.Phone!.Trim());
        command.Parameters.AddWithValue("$birth", date.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
        command.Parameters.AddWithValue("$occupation", input.Occupation!);
        command.Parameters.AddWithValue("$sex", input.Sex!);
        command.Parameters.AddWithValue("$profile", input.ProfileBase64!);
        var id = Convert.ToInt64(await command.ExecuteScalarAsync(cancellationToken), CultureInfo.InvariantCulture);
        return Results.Json(new { id, message = "save data success" }, statusCode: 201);
    }
    catch (SqliteException ex)
    {
        logger.LogError(ex, "Profile insert failed");
        return Results.Json(new { message = "Unable to save data" }, statusCode: 500);
    }
});
app.Run(Environment.GetEnvironmentVariable("PROFILE_URL") ?? "http://127.0.0.1:8082");

record Profile(string? FirstName, string? LastName, string? Email, string? Phone, string? BirthDay, string? Occupation, string? Sex, string? ProfileBase64);

static class ProfileRules
{
    public static readonly string[] Occupations = ["Software Developer", "Engineer", "Teacher", "Accountant", "Student", "Other"];

    public static (Dictionary<string, string> Errors, DateOnly Date) Validate(Profile p)
    {
        var errors = new Dictionary<string, string>();
        if (string.IsNullOrWhiteSpace(p.FirstName) || p.FirstName.Trim().EnumerateRunes().Count() > 100) errors["firstName"] = "Enter a first name (1–100 characters).";
        if (string.IsNullOrWhiteSpace(p.LastName) || p.LastName.Trim().EnumerateRunes().Count() > 100) errors["lastName"] = "Enter a last name (1–100 characters).";
        var email = p.Email?.Trim() ?? "";
        if (email.Length > 254 || !Regex.IsMatch(email, @"^[^\s@]+@[^\s@]+\.[^\s@]+$")) errors["email"] = "Enter a valid email address.";
        if (!Regex.IsMatch(p.Phone?.Trim() ?? "", @"^\+?[0-9]{8,15}$")) errors["phone"] = "Enter 8–15 digits, optionally starting with +.";
        if (!DateOnly.TryParseExact(p.BirthDay, "dd/MM/yyyy", CultureInfo.InvariantCulture, DateTimeStyles.None, out var date) ||
            date > DateOnly.FromDateTime(DateTime.UtcNow)) errors["birthDay"] = "Enter a valid past or current date (DD/MM/YYYY).";
        if (!Occupations.Contains(p.Occupation)) errors["occupation"] = "Select an occupation.";
        if (p.Sex is not ("Male" or "Female")) errors["sex"] = "Select Male or Female.";
        try
        {
            var value = p.ProfileBase64 ?? "";
            byte[] bytes = Convert.FromBase64String(value);
            if (bytes.Length == 0 || bytes.Length > 2 * 1024 * 1024 || Convert.ToBase64String(bytes) != value)
                errors["profileBase64"] = "Select a profile image up to 2 MB.";
            else if (!IsImage(bytes)) errors["profileBase64"] = "Use a PNG, JPEG or WebP image.";
        }
        catch (FormatException) { errors["profileBase64"] = "Select a profile image up to 2 MB."; }
        return (errors, date);
    }

    private static bool IsImage(ReadOnlySpan<byte> bytes) =>
        bytes.StartsWith(new byte[] {137,80,78,71,13,10,26,10}) ||
        bytes.StartsWith(new byte[] {255,216,255}) ||
        (bytes.Length >= 14 && bytes[..4].SequenceEqual("RIFF"u8) && bytes[8..14].SequenceEqual("WEBPVP"u8));
}
