using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Application;

/// <summary>Read-only counts by receiving/selling club. Cross-region moves are
/// recorded twice in storage, but each metric attributes them just once.</summary>
public static class MarketMetrics
{
    public static CourseMarketMetrics Summarize(string region,Gender gender,int year,
        IReadOnlyList<CourseTeam> teams,ManagementState state,IReadOnlyDictionary<string,int> birthYears)
    {
        var arrivals=state.Movements.Where(m=>m.To is not null&&(m.Kind is "Traspaso" or "Agente libre" or "Cesión" or "Traspaso interregional" or "Agente libre interregional"))
            .Distinct().ToLookup(m=>m.To!);
        var sales=state.Movements.Where(m=>m.From is not null&&(m.Kind is "Traspaso" or "Traspaso interregional")).Distinct().ToLookup(m=>m.From!);
        var divisions=teams.Where(t=>t.ParentId is null&&state.Funds.ContainsKey(t.TeamId)).GroupBy(t=>t.Division).OrderBy(g=>g.Key).Select(g=>
        {
            var incoming=g.SelectMany(t=>arrivals[t.TeamId]).ToArray();
            var outgoing=g.SelectMany(t=>sales[t.TeamId]).ToArray();
            var funds=g.Select(t=>state.Funds[t.TeamId]).ToArray();
            long Available(CourseTeam t)
            {
                var f=state.Funds[t.TeamId];var a=state.Accounts.GetValueOrDefault(t.TeamId);
                return f.Status=="Solvente"?Math.Max(0,Math.Min(f.TransferLimit-(a?.TransfersOut??0)-(a?.ForeignTransfersOut??0),
                    f.Balance-f.CashReserve-(long)(f.Debt*.27))):0;
            }
            var budgets=g.Select(Available).ToArray();
            var ages=incoming.Where(m=>birthYears.TryGetValue(m.PlayerId,out int birth)&&birth>0&&year-birth is >=15 and <=50)
                .Select(m=>year-birthYears[m.PlayerId]).ToArray();
            return new MarketDivisionMetrics(g.Key,g.Count(),funds.Count(f=>f.Status=="Solvente"),budgets.Count(b=>b>0),g.Count(t=>arrivals[t.TeamId].Any()),
                incoming.Count(m=>m.Kind=="Traspaso"),incoming.Count(m=>m.Kind=="Agente libre"),incoming.Count(m=>m.Kind=="Cesión"),
                incoming.Count(m=>m.Kind=="Traspaso interregional"),incoming.Count(m=>m.Kind=="Agente libre interregional"),
                outgoing.Count(m=>m.Kind=="Traspaso"),outgoing.Count(m=>m.Kind=="Traspaso interregional"),
                incoming.Where(m=>m.Kind=="Traspaso").Sum(m=>m.Fee),incoming.Where(m=>m.Kind=="Traspaso interregional").Sum(m=>m.Fee),
                budgets.Sum(),funds.Sum(f=>f.Balance),funds.Sum(f=>f.Debt),ages.Length==0?null:Math.Round(ages.Average(),2));
        }).ToArray();
        return new(region,gender.ToString(),year,state.SettledYear,divisions,state.InternationalMarket,state.DomesticMarket);
    }
}
