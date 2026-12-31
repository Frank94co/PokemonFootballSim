# Build context must be the repository root (docker build -f dotnet/Dockerfile .).
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY catalogo_*.json ./
COPY dotnet/Directory.Build.props dotnet/global.json dotnet/
COPY dotnet/Data/ dotnet/Data/
COPY dotnet/src/ dotnet/src/
WORKDIR /src/dotnet
RUN dotnet publish src/Web/Web.csproj -c Release -o /publish --no-self-contained

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /publish/ ./
RUN mkdir -p /data/keys /data/backups && chown -R "$APP_UID" /data
USER $APP_UID
ENV ASPNETCORE_HTTP_PORTS=8080 \
    ASPNETCORE_ENVIRONMENT=Production \
    Site__Mode=Public \
    Site__KeysDirectory=/data/keys \
    ConnectionStrings__Football="Data Source=/data/football-v2.db"
EXPOSE 8080
ENTRYPOINT ["dotnet","Web.dll"]
