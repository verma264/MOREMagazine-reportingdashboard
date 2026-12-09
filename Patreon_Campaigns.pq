// Query name: Patreon_Campaigns   (one-off: find your campaign ID, copy it into the PatreonCampaignId parameter)
// Needs text parameter PatreonToken = the Creator Access Token from patreon.com/portal/registration/register-clients
let
    Response = Json.Document(
        Web.Contents(
            "https://www.patreon.com/api/oauth2/v2",
            [
                RelativePath = "campaigns",
                Query = [#"fields[campaign]" = "created_at,creation_name"],
                Headers = [Authorization = "Bearer " & PatreonToken, #"User-Agent" = "more-dashboard"]
            ]
        )
    ),
    Rows = List.Transform(Response[data], each Record.Combine({[campaign_id = _[id]], _[attributes]})),
    Result = Table.FromRecords(Rows, {"campaign_id", "creation_name", "created_at"}, MissingField.UseNull)
in
    Result
