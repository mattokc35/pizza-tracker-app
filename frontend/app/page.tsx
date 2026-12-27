import Link from "next/link";
import Stack from "@mui/material/Stack";
import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import Card from "@mui/material/Card";
import CardActionArea from "@mui/material/CardActionArea";
import CardContent from "@mui/material/CardContent";
import Button from "@mui/material/Button";
import Chip from "@mui/material/Chip";
import Alert from "@mui/material/Alert";
import AddIcon from "@mui/icons-material/Add";
import LocalPizzaIcon from "@mui/icons-material/LocalPizza";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import { listPizzerias } from "@/lib/api";
import { formatAverageRating } from "@/lib/format";

export default async function HomePage() {
  let pizzerias;
  let loadError: string | null = null;
  try {
    pizzerias = await listPizzerias();
  } catch {
    loadError =
      "Could not reach the backend API. Is it running at NEXT_PUBLIC_API_URL?";
  }

  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: "column", sm: "row" }}
        spacing={2}
        sx={{
          justifyContent: "space-between",
          alignItems: { xs: "flex-start", sm: "flex-end" },
        }}
      >
        <Box>
          <Typography variant="h4" component="h1" gutterBottom>
            Pizzerias
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {pizzerias ? `${pizzerias.items.length} pizzerias tracked` : " "}
          </Typography>
        </Box>
        <Button
          component={Link}
          href="/pizzerias/new"
          variant="contained"
          startIcon={<AddIcon />}
        >
          Add Pizzeria
        </Button>
      </Stack>

      {loadError && <Alert severity="error">{loadError}</Alert>}

      {pizzerias && pizzerias.items.length === 0 && (
        <Typography variant="body2" color="text.secondary">
          No pizzerias yet.{" "}
          <Link href="/pizzerias/new" style={{ textDecoration: "underline" }}>
            Add one
          </Link>
          .
        </Typography>
      )}

      <Stack spacing={1.5}>
        {pizzerias?.items.map((p) => (
          <Card key={p.id} variant="outlined">
            <CardActionArea component={Link} href={`/pizzerias/${p.id}`}>
              <CardContent
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 2,
                  "&:last-child": { pb: 2 },
                }}
              >
                <Box
                  sx={{
                    width: 44,
                    height: 44,
                    borderRadius: 2,
                    flexShrink: 0,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    background: (theme) =>
                      `linear-gradient(135deg, ${theme.palette.primary.main}, ${theme.palette.primary.dark})`,
                  }}
                >
                  <LocalPizzaIcon sx={{ color: "primary.contrastText" }} />
                </Box>
                <Box sx={{ flex: 1, minWidth: 0 }}>
                  <Typography variant="subtitle1" noWrap sx={{ fontWeight: 700 }}>
                    {p.name}
                  </Typography>
                  {p.address && (
                    <Typography variant="body2" color="text.secondary" noWrap>
                      {p.address}
                    </Typography>
                  )}
                </Box>
                <Chip
                  label={formatAverageRating(p.average_rating)}
                  size="small"
                  color={p.average_rating != null ? "primary" : "default"}
                  variant={p.average_rating != null ? "filled" : "outlined"}
                />
                <ChevronRightIcon sx={{ color: "text.secondary" }} />
              </CardContent>
            </CardActionArea>
          </Card>
        ))}
      </Stack>
    </Stack>
  );
}
