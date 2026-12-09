// Query name: Wix_Articles   (this becomes your `articles` dimension table)
let
    Source = fnWixCollection("articles", {"slug", "title", "publish_date", "vertical", "format", "author"}),
    Cleaned = Table.TransformColumns(
        Source,
        {
            {"slug", each if _ = null then null else Text.Lower(Text.Trim(_)), type text},
            {"publish_date", each if _ = null then null else DateTime.Date(DateTimeZone.SwitchZone(DateTimeZone.FromText(_), 0)), type date}
        }
    ),
    Typed = Table.TransformColumnTypes(Cleaned, {{"title", type text}, {"vertical", type text}, {"format", type text}, {"author", type text}})
in
    Typed
