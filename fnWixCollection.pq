// Query name: fnWixCollection
// Power BI: Home > New Source > Blank Query > Advanced Editor > paste > rename query.
// Needs 2 text parameters: WixFunctionsBase (e.g. https://www.moremagazine.org/_functions) and WixApiKey.
// When prompted for credentials on the Web source, choose "Anonymous" (the key travels in the header).
(collection as text, columns as list) as table =>
let
    PageSize = 500,
    GetPage = (skip as number) as record =>
        Json.Document(
            Web.Contents(
                WixFunctionsBase,
                [
                    RelativePath = "collection/" & collection,
                    Query = [skip = Text.From(skip), limit = Text.From(PageSize)],
                    Headers = [#"x-api-key" = WixApiKey]
                ]
            )
        ),
    Pages = List.Generate(
        () => [skip = 0, page = GetPage(0)],
        (s) => List.Count(s[page][items]) > 0,
        (s) => [skip = s[skip] + PageSize, page = GetPage(s[skip] + PageSize)],
        (s) => s[page][items]
    ),
    AllItems = List.Combine(Pages),
    Result = Table.FromRecords(AllItems, columns, MissingField.UseNull)
in
    Result
