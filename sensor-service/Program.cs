using System.Globalization;
using LibreHardwareMonitor.Hardware;
using Microsoft.Extensions.Hosting.WindowsServices;

var builder = WebApplication.CreateBuilder(args);
builder.Host.UseWindowsService(options =>
{
    options.ServiceName = "PC Command Center Sensor Service";
});
builder.WebHost.UseUrls("http://127.0.0.1:18085");
builder.Services.AddSingleton<HardwareReader>();
builder.Services.AddHostedService(sp => sp.GetRequiredService<HardwareReader>());
var app = builder.Build();

app.MapGet("/health", () => Results.Json(new { ok = true, service = "PC Command Center Sensor Service" }));
app.MapGet("/data.json", (HardwareReader reader) => Results.Json(reader.GetSnapshot()));
app.MapGet("/", () => Results.Redirect("/data.json"));
app.Run();

sealed class HardwareReader : BackgroundService
{
    private readonly ILogger<HardwareReader> _logger;
    private readonly object _gate = new();
    private readonly Computer _computer = new()
    {
        IsCpuEnabled = true,
        IsGpuEnabled = true,
        IsMemoryEnabled = true,
        IsMotherboardEnabled = true,
        IsControllerEnabled = true,
        IsStorageEnabled = true
    };
    private object _snapshot = new
    {
        Text = "PC Command Center Sensor Service",
        Children = Array.Empty<object>()
    };

    public HardwareReader(ILogger<HardwareReader> logger) => _logger = logger;

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        try
        {
            _computer.Open();
            _logger.LogInformation("LibreHardwareMonitorLib initialized.");
            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    lock (_gate)
                    {
                        foreach (IHardware hardware in _computer.Hardware)
                            UpdateTree(hardware);
                        _snapshot = BuildTree();
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Sensor refresh failed.");
                }
                await Task.Delay(TimeSpan.FromSeconds(1), stoppingToken);
            }
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Sensor service could not initialize hardware access.");
            throw;
        }
        finally
        {
            try { _computer.Close(); } catch { }
        }
    }

    private static void UpdateTree(IHardware hardware)
    {
        hardware.Update();
        foreach (IHardware child in hardware.SubHardware)
            UpdateTree(child);
    }

    private object GetHardwareNode(IHardware hardware)
    {
        var children = new List<object>();
        foreach (ISensor sensor in hardware.Sensors)
        {
            if (sensor.Value is float value)
            {
                children.Add(new
                {
                    Text = sensor.Name,
                    Type = sensor.SensorType.ToString(),
                    Value = value.ToString("0.###", CultureInfo.InvariantCulture),
                    Children = Array.Empty<object>()
                });
            }
        }
        foreach (IHardware child in hardware.SubHardware)
            children.Add(GetHardwareNode(child));

        return new
        {
            Text = hardware.Name,
            Type = hardware.HardwareType.ToString(),
            Children = children
        };
    }

    private object BuildTree()
    {
        return new
        {
            Text = Environment.MachineName,
            Children = _computer.Hardware.Select(GetHardwareNode).ToArray()
        };
    }

    public object GetSnapshot()
    {
        lock (_gate) return _snapshot;
    }
}
