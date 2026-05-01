import { useEffect } from "react";

import { useAppDispatch } from "./app/store";
import { SplitLayout } from "./components/layout/SplitLayout";
import { fetchCurrentInteractionThunk } from "./features/interaction/interactionSlice";

export default function App() {
  const dispatch = useAppDispatch();

  useEffect(() => {
    void dispatch(fetchCurrentInteractionThunk());
  }, [dispatch]);

  return <SplitLayout />;
}
