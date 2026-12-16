using System;
using UnityEngine;

namespace NavBharat.Core
{
    /// <summary>
    /// WGS84 coordinate plus the one conversion the whole app uses.
    /// Metres are relative to an India-wide anchor; z is north, x is east.
    /// Mirrors tools/geodata/geo_common.py exactly, so mesh space and geo space agree.
    /// </summary>
    [Serializable]
    public struct GeoCoordinate
    {
        public double Latitude;
        public double Longitude;

        public const double AnchorLatitude = 22.0;
        public const double AnchorLongitude = 79.0;
        public const double MetresPerDegreeLatitude = 110574.0;

        public static double MetresPerDegreeLongitude
        {
            get { return 111320.0 * Math.Cos(AnchorLatitude * Math.PI / 180.0); }
        }

        public GeoCoordinate(double latitude, double longitude)
        {
            Latitude = latitude;
            Longitude = longitude;
        }

        /// <summary>Local metric offset from the anchor: (east metres, north metres).</summary>
        public Vector2 ToLocalMetres()
        {
            return new Vector2(
                (float)((Longitude - AnchorLongitude) * MetresPerDegreeLongitude),
                (float)((Latitude - AnchorLatitude) * MetresPerDegreeLatitude));
        }

        /// <summary>Unity world position, optionally recentred so a district sits near the origin.</summary>
        public Vector3 ToUnity(Vector2 recentreMetres, float height = 0f)
        {
            Vector2 local = ToLocalMetres();
            return new Vector3(local.x - recentreMetres.x, height, local.y - recentreMetres.y);
        }

        public static GeoCoordinate FromUnity(Vector3 world, Vector2 recentreMetres)
        {
            double east = world.x + recentreMetres.x;
            double north = world.z + recentreMetres.y;
            return new GeoCoordinate(
                north / MetresPerDegreeLatitude + AnchorLatitude,
                east / MetresPerDegreeLongitude + AnchorLongitude);
        }

        public static double DistanceKm(GeoCoordinate a, GeoCoordinate b)
        {
            const double r = 6371.0088;
            double p1 = a.Latitude * Math.PI / 180.0;
            double p2 = b.Latitude * Math.PI / 180.0;
            double dp = p2 - p1;
            double dl = (b.Longitude - a.Longitude) * Math.PI / 180.0;
            double h = Math.Sin(dp / 2) * Math.Sin(dp / 2) +
                       Math.Cos(p1) * Math.Cos(p2) * Math.Sin(dl / 2) * Math.Sin(dl / 2);
            return 2 * r * Math.Asin(Math.Sqrt(h));
        }

        public override string ToString()
        {
            return string.Format("{0:F4}, {1:F4}", Latitude, Longitude);
        }
    }
}
