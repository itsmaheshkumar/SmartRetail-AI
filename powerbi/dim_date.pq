// Paste into the existing dim_date query's Advanced Editor.
// ProjectRoot is a Text parameter, e.g. C:\Users\itsma\Documents\SmartRetail-AI
// Calendar padding is report metadata only: no CSV or historical fact is changed.
let
    Raw = Csv.Document(
        File.Contents(ProjectRoot & "\data\exports\bi\dim_date.csv"),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    Headers = Table.PromoteHeaders(Raw, [PromoteAllScalars=true]),
    Source = Table.TransformColumnTypes(Headers, {
        {"date_key", Int64.Type}, {"calendar_date", type date}, {"month_start", type date},
        {"year", Int64.Type}, {"month", Int64.Type}, {"iso_weekday", Int64.Type},
        {"source_wday", Int64.Type}, {"wm_yr_wk", Int64.Type},
        {"snap_CA", Int64.Type}, {"snap_TX", Int64.Type}, {"snap_WI", Int64.Type},
        {"d", type text}, {"weekday", type text},
        {"event_name_1", type text}, {"event_type_1", type text},
        {"event_name_2", type text}, {"event_type_2", type text}
    }, "en-US"),
    FirstDate = Date.StartOfYear(List.Min(Source[calendar_date])),
    LastDate = Date.EndOfYear(List.Max(Source[calendar_date])),
    Dates = Table.FromList(
        List.Dates(FirstDate, Duration.Days(LastDate - FirstDate) + 1, #duration(1,0,0,0)),
        Splitter.SplitByNothing(), {"calendar_date"}
    ),
    TypedDates = Table.TransformColumnTypes(Dates, {{"calendar_date", type date}}),
    Joined = Table.NestedJoin(TypedDates, {"calendar_date"}, Source, {"calendar_date"}, "Historical", JoinKind.LeftOuter),
    Flagged = Table.AddColumn(Joined, "Has Historical Rows", each not Table.IsEmpty([Historical]), type logical),
    // Recompute only calendar-derived attributes. Preserve all source event/week/SNAP fields.
    KeepColumns = List.RemoveItems(Table.ColumnNames(Source),
        {"calendar_date", "year", "month", "month_start", "iso_weekday", "weekday"}),
    Expanded = Table.ExpandTableColumn(Flagged, "Historical", KeepColumns, KeepColumns),
    NewKey = Table.AddColumn(Expanded, "CalendarKey", each
        if [date_key] <> null then [date_key] else Duration.Days([calendar_date] - #date(2011,1,28)), Int64.Type),
    DropOldKey = Table.RemoveColumns(NewKey, {"date_key"}),
    Key = Table.RenameColumns(DropOldKey, {{"CalendarKey", "date_key"}}),
    Year = Table.AddColumn(Key, "year", each Date.Year([calendar_date]), Int64.Type),
    Month = Table.AddColumn(Year, "month", each Date.Month([calendar_date]), Int64.Type),
    MonthStart = Table.AddColumn(Month, "month_start", each Date.StartOfMonth([calendar_date]), type date),
    WeekdayNumber = Table.AddColumn(MonthStart, "iso_weekday", each Date.DayOfWeek([calendar_date], Day.Monday) + 1, Int64.Type),
    Weekday = Table.AddColumn(WeekdayNumber, "weekday", each Date.DayOfWeekName([calendar_date], "en-US"), type text),
    YearMonth = Table.AddColumn(Weekday, "Year Month", each Date.ToText([calendar_date], "yyyy-MM", "en-US"), type text),
    YearMonthSort = Table.AddColumn(YearMonth, "Year Month Sort", each [year] * 100 + [month], Int64.Type),
    Sorted = Table.Sort(YearMonthSort, {{"calendar_date", Order.Ascending}})
in
    Sorted
