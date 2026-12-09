// Query name: Patreon_Members
// Needs text parameters: PatreonToken, PatreonCampaignId.
// Deliberately does NOT request names or emails: the dashboard only needs status, tier and money.
let
    Base = "https://www.patreon.com/api/oauth2/v2",
    PageSize = 1000,
    MemberFields = {"patron_status", "currently_entitled_amount_cents", "lifetime_support_cents", "last_charge_date", "last_charge_status", "pledge_relationship_start", "pledge_cadence", "will_pay_amount_cents", "is_follower"},

    GetPage = (cursor as nullable text) as record =>
        let
            baseQuery = [
                include = "currently_entitled_tiers",
                #"fields[member]" = Text.Combine(MemberFields, ","),
                #"fields[tier]" = "title,amount_cents",
                #"page[count]" = Text.From(PageSize)
            ],
            q = if cursor = null then baseQuery else Record.AddField(baseQuery, "page[cursor]", cursor)
        in
            Json.Document(
                Web.Contents(
                    Base,
                    [
                        RelativePath = "campaigns/" & PatreonCampaignId & "/members",
                        Query = q,
                        Headers = [Authorization = "Bearer " & PatreonToken, #"User-Agent" = "more-dashboard"]
                    ]
                )
            ),

    NextCursor = (r as record) as nullable text =>
        try r[meta][pagination][cursors][next] otherwise null,

    Pages = List.Generate(
        () => [page = GetPage(null)],
        (s) => s[page] <> null,
        (s) => [page = let c = NextCursor(s[page]) in if c = null then null else GetPage(c)],
        (s) => s[page]
    ),

    Members = List.Combine(List.Transform(Pages, each _[data])),
    Included = List.Combine(List.Transform(Pages, each try _[included] otherwise {})),

    TierRows = List.Transform(
        List.Select(Included, each _[type] = "tier"),
        each [tier_id = _[id], tier_title = try _[attributes][title] otherwise null, tier_amount_cents = try _[attributes][amount_cents] otherwise null]
    ),
    Tiers = Table.Distinct(Table.FromRecords(TierRows, {"tier_id", "tier_title", "tier_amount_cents"}, MissingField.UseNull), {"tier_id"}),

    MemberRows = List.Transform(
        Members,
        (m) =>
            let
                tierIds = try m[relationships][currently_entitled_tiers][data] otherwise {},
                head = [member_id = m[id], tier_id = if List.Count(tierIds) > 0 then tierIds{0}[id] else null]
            in
                Record.Combine({head, m[attributes]})
    ),
    MemberTable = Table.FromRecords(MemberRows, {"member_id", "tier_id"} & MemberFields, MissingField.UseNull),

    Joined = Table.NestedJoin(MemberTable, "tier_id", Tiers, "tier_id", "tier", JoinKind.LeftOuter),
    Expanded = Table.ExpandTableColumn(Joined, "tier", {"tier_title", "tier_amount_cents"}),

    Typed = Table.TransformColumnTypes(
        Expanded,
        {
            {"currently_entitled_amount_cents", Int64.Type},
            {"lifetime_support_cents", Int64.Type},
            {"will_pay_amount_cents", Int64.Type},
            {"tier_amount_cents", Int64.Type},
            {"last_charge_date", type datetimezone},
            {"pledge_relationship_start", type datetimezone}
        }
    ),
    WithPaid = Table.AddColumn(Typed, "is_paid", each ([currently_entitled_amount_cents] ?? 0) > 0, type logical),
    WithUsd = Table.AddColumn(WithPaid, "monthly_usd", each ([currently_entitled_amount_cents] ?? 0) / 100, type number)
in
    WithUsd
