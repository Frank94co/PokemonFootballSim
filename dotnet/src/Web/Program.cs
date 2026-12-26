using PokemonFootballSim.Infrastructure;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddRazorPages();
builder.Services.AddFootball(builder.Configuration);
builder.Services.AddHostedService<PokemonFootballSim.Web.SimulationWorker>();
var app = builder.Build();
await app.Services.InitializeFootball();
app.UseStaticFiles();
app.MapRazorPages();
app.Run();
