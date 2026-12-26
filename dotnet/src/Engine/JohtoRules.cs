using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Engine;

public static class JohtoRules
{
    private static readonly int[][] Counts =
    [
        [10,10,20,30,60,162], [12,12,22,30,60,156], [14,14,24,30,54,156],
        [16,16,24,30,54,152], [18,18,24,30,54,148], [20,20,24,30,54,144]
    ];

    public static int Phase(IEnumerable<CourseTeam> teams)
    {
        var counts=teams.GroupBy(t=>t.Division).OrderBy(g=>g.Key).Select(g=>g.Count()).ToArray();
        var phase=Array.FindIndex(Counts,n=>n.SequenceEqual(counts));
        return phase>=0?phase:throw new InvalidOperationException("La composición de Johto no coincide con una fase de la reforma.");
    }

    public static int[] Capacity(int phase,int division)
    {
        int n=Counts[phase][division-1],groups=division switch{1 or 2=>1,3=>2,4=>3,5=>phase==0?3:6,6=>9,_=>throw new ArgumentOutOfRangeException(nameof(division))};
        return Enumerable.Range(0,groups).Select(i=>n/groups+(i<n%groups?1:0)).ToArray();
    }

    public static (int Legs,bool Split) Format(int phase,int division)
    {
        if(phase==0)return (division<=4?4:2,false);
        var size=Capacity(phase,division)[0];
        if(division<=3&&size==12)return (3,true);
        return (division is 3 or 4 or 5?4:2,false);
    }

    // Balance the five single-round fixtures against the 33 already played.
    public static void BalanceSplit(IList<Fixture> fixtures,IReadOnlyDictionary<string,int> previousHomes)
    {
        var ids=previousHomes.Keys.Order(StringComparer.Ordinal).ToArray();
        var index=ids.Select((id,i)=>(id,i)).ToDictionary(x=>x.id,x=>x.i);
        var baseline=ids.Select(id=>previousHomes[id]).ToArray();
        var edges=fixtures.Select(f=>(Home:index[f.HomeId],Away:index[f.AwayId])).ToArray();
        var homes=new int[baseline.Length];int bestCost=int.MaxValue,bestMask=0;
        for(int mask=0;mask<(1<<edges.Length);mask++)
        {
            baseline.CopyTo(homes,0);
            for(int j=0;j<edges.Length;j++)homes[(mask&(1<<j))==0?edges[j].Home:edges[j].Away]++;
            int cost=homes.Sum(x=>(x-19)*(x-19));
            if(cost<bestCost){bestCost=cost;bestMask=mask;if(cost==0)break;}
        }
        for(int j=0;j<fixtures.Count;j++)
            if((bestMask&(1<<j))!=0)(fixtures[j].HomeId,fixtures[j].AwayId)=(fixtures[j].AwayId,fixtures[j].HomeId);
    }
}
