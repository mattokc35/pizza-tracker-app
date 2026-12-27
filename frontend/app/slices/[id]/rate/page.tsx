import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { RatingForm } from "@/components/RatingForm";

export default function RateSlicePage({ params }: { params: { id: string } }) {
  return (
    <Stack spacing={3} sx={{ maxWidth: 640 }}>
      <Typography variant="h4" component="h1">
        Rate this Slice
      </Typography>
      <RatingForm sliceId={params.id} />
    </Stack>
  );
}
