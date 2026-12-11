// =====================================================================
//  Costa Rica Tourism Analytics | Power Query (M)
//  1) Create a text parameter named DataFolder with the full path of the
//     repository's data\processed folder, ending in a backslash, e.g.
//     C:\Users\you\Documents\costa-rica-tourism-analytics\data\processed\
//  2) Create one blank query per table below (Home > New Source > Blank Query >
//     Advanced Editor), paste the code and name the query as in the header.
// =====================================================================


// ---------- Query name: dim_date ----------
let
    Source  = Csv.Document(File.Contents(DataFolder & "dim_date.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed   = Table.TransformColumnTypes(Headers, {
        {"date_id", Int64.Type}, {"month_index", Int64.Type}, {"date", type date},
        {"year", Int64.Type}, {"month", Int64.Type}, {"month_name", type text},
        {"month_short", type text}, {"quarter", type text}, {"season", type text}, {"period", type text}
    }, "en-US")
in
    Typed


// ---------- Query name: dim_country ----------
let
    Source  = Csv.Document(File.Contents(DataFolder & "dim_country.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed   = Table.TransformColumnTypes(Headers, {
        {"country_id", Int64.Type}, {"country_key", type text}, {"country_es", type text},
        {"country_en", type text}, {"iso3", type text}, {"is_residual_group", Int64.Type},
        {"region_es", type text}, {"region_en", type text}, {"region_sort", Int64.Type}
    }, "en-US")
in
    Typed


// ---------- Query name: dim_entry_point ----------
let
    Source  = Csv.Document(File.Contents(DataFolder & "dim_entry_point.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed   = Table.TransformColumnTypes(Headers, {
        {"entry_point_id", Int64.Type}, {"entry_point_code", type text}, {"entry_point_name", type text},
        {"mode", type text}, {"province", type text}, {"sort_order", Int64.Type}
    }, "en-US")
in
    Typed


// ---------- Query name: fact_arrivals ----------
let
    Source  = Csv.Document(File.Contents(DataFolder & "fact_arrivals.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed   = Table.TransformColumnTypes(Headers, {
        {"date_id", Int64.Type}, {"country_id", Int64.Type}, {"entry_point_id", Int64.Type}, {"arrivals", Int64.Type}
    }, "en-US")
in
    Typed
