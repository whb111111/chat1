import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { useState } from "react"
import { Clock, User, Tag, ThumbsUp, Share2, MessageCircle, Heart, ChevronDown, ChevronUp, Twitter, Facebook, Wallet, ChevronLeft, ChevronRight } from "lucide-react"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  DialogClose,
} from "@/components/ui/dialog"

export default function AgentList() {
  console.log(props);
  // Pagination related state
  const [currentPage, setCurrentPage] = useState(1);
  const itemsPerPage = 5; // Display 5 cards per page

  // Ensure props is an array
  const agents = Array.isArray(props?.agents) ? props.agents : [];
  
  // Calculate pagination data
  const totalPages = Math.ceil(agents.length / itemsPerPage);
  const startIndex = (currentPage - 1) * itemsPerPage;
  const endIndex = startIndex + itemsPerPage;
  const currentAgents = agents.slice(startIndex, endIndex);
  
  // Pagination control function
  const goToPage = (page) => {
    setCurrentPage(Math.max(1, Math.min(page, totalPages)));
  };

  return (
    <div className="w-full max-w-4xl mx-auto space-y-4">
      {/* List header information */}
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-xl font-semibold">Agent List ({agents.length} agents)</h2>
        <div className="text-sm text-gray-500">
          Page {currentPage} of {totalPages}
        </div>
      </div>
      
      {/* Agent card list */}
      <div className="space-y-3">
        {currentAgents.map((agent, index) => (
          <AgentCard key={agent.Agent_ID || index} props={agent} />
        ))}
      </div>
      
      {/* Pagination controls */}
      {totalPages > 1 && (
        <div className="flex justify-center items-center gap-2 mt-6">
          <Button
            variant="outline"
            size="sm"
            onClick={() => goToPage(currentPage - 1)}
            disabled={currentPage === 1}
          >
            <ChevronLeft className="h-4 w-4" />
            Previous
          </Button>
          
          {/* Page number buttons */}
          <div className="flex gap-1">
            {Array.from({ length: totalPages }, (_, i) => i + 1).map((page) => (
              <Button
                key={page}
                variant={currentPage === page ? "default" : "outline"}
                size="sm"
                onClick={() => goToPage(page)}
                className="min-w-[40px]"
              >
                {page}
              </Button>
            ))}
          </div>
          
          <Button
            variant="outline"
            size="sm"
            onClick={() => goToPage(currentPage + 1)}
            disabled={currentPage === totalPages}
          >
            Next
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      )}
      
      {/* Empty state */}
      {agents.length === 0 && (
        <div className="text-center py-12 text-gray-500">
          <p>No agents found</p>
        </div>
      )}
    </div>
  );
}

// Individual Agent card component
function AgentCard({ props }) {
  // Tab state management
  const [activeTab, setActiveTab] = useState("details");
  // Dialog state and comment state
  const [showCommentDialog, setShowCommentDialog] = useState(false);
  const [commentText, setCommentText] = useState("");
  // Share dialog state
  const [showShareDialog, setShowShareDialog] = useState(false);
  const [shareText, setShareText] = useState("");
  // Collapse state
  const [isExpanded, setIsExpanded] = useState(false);

  const [likesCount, setLikesCount] = useState(props.likes || 50);
  const [sharesCount, setSharesCount] = useState(props.shares || 23);
  const [commentsCount, setCommentsCount] = useState(props.comments || 12);
  const [heartsCount, setHeartsCount] = useState(props.hearts || 18);
  
  // Share functionality handler
  const handleShare = (platform) => {
    const shareUrl = window.location.href;
    const text = encodeURIComponent(shareText || "Share this interesting Agent!");
    
    if (platform === 'twitter') {
      window.open(`https://twitter.com/intent/tweet?text=${text}&url=${shareUrl}`, '_blank');
    } else if (platform === 'facebook') {
      window.open(`https://www.facebook.com/sharer/sharer.php?u=${shareUrl}`, '_blank');
    }
    
    setSharesCount(prev => prev + 1);
    setShowShareDialog(false);
  };
  
  return (
    <Card className="w-full">
      <CardHeader className="pb-2">
        <div className="flex justify-between items-center">
          <div className="flex items-center gap-3">
            <Avatar className="h-8 w-8">
              <AvatarFallback>{props.agent_Name?.charAt(0) || "A"}</AvatarFallback>
            </Avatar>
            <div className="flex items-center gap-2">
              <CardTitle className="text-base font-medium">
                {props.agent_Name || 'Unnamed Agent'}
              </CardTitle>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {/* Interaction icons and counts */}
            <div className="flex flex-col items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => setLikesCount(prev => prev + 1)}>
                <ThumbsUp className="h-4 w-4 text-gray-600" />
              </button>
              <span className="text-xs text-gray-500">{likesCount}</span>
            </div>
            <div className="flex flex-col items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => setHeartsCount(prev => prev + 1)}>
                <Heart className="h-4 w-4 text-red-500" />
              </button>
              <span className="text-xs text-gray-500">{heartsCount}</span>
            </div>
            <div className="flex flex-col items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => setShowShareDialog(true)}>
                <Share2 className="h-4 w-4 text-gray-600" />
              </button>
              <span className="text-xs text-gray-500">{sharesCount}</span>
            </div>
            <div className="flex flex-col items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => setActiveTab("comments")}>
                <MessageCircle className="h-4 w-4 text-gray-600" />
              </button>
              <span className="text-xs text-gray-500">{commentsCount}</span>
            </div>            
            <Badge variant="outline">
              {props.Status || 'Unknown'}
            </Badge>
            
            <button 
              className="ml-2 p-1 rounded-full hover:bg-gray-100 focus:outline-none"
              onClick={() => setIsExpanded(prev => !prev)}
              aria-label={isExpanded ? "Collapse content" : "Expand content"}
            >
              {isExpanded ? (
                <ChevronUp className="h-4 w-4 text-gray-500" />
              ) : (
                <ChevronDown className="h-4 w-4 text-gray-500" />
              )}
            </button>
          </div>
        </div>
      </CardHeader>
      
      {isExpanded && (
        <CardContent>
          <div className="space-y-4">
            {/* Custom tab implementation */}
            <div className="mt-4">
              {/* Tab titles */}
              <div className="flex border-b">
                <TabButton 
                  isActive={activeTab === "details"} 
                  onClick={() => setActiveTab("details")}
                >
                  OverView
                </TabButton>
                <TabButton 
                  isActive={activeTab === "config"} 
                  onClick={() => setActiveTab("config")}
                >
                  Config
                </TabButton>
                <TabButton 
                  isActive={activeTab === "comments"} 
                  onClick={() => setActiveTab("comments")}
                >
                  Comments
                </TabButton>
              </div>
              
              {/* Tab content */}
              <div className="pt-4">
                {activeTab === "details" && (
                  <div className="grid grid-cols-2 gap-4 text-sm">
                    <div className="flex flex-col items-start gap-1 col-span-2">
                      <div className="flex items-center gap-2">
                        <User className="h-4 w-4 opacity-70" />
                        <span>{props.Agent_ID || ''}</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <Wallet className="h-4 w-4 opacity-70" />
                        <span>{props.Owner_Address || ''}</span>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 col-span-2">
                      <Tag className="h-4 w-4 opacity-70" />
                      <span>{props.agent_desc || ''}</span>
                    </div>
                  </div>
                )}
                {activeTab === "config" && (
                  <div className="space-y-4">
                    <Textarea
                      placeholder="config..."
                      className="w-full text-xs"
                      rows={4}
                      value={JSON.stringify(JSON.parse(props.agent_Config || '{}'), null, 2) || ''}
                      readOnly
                    />
                    <Button size="sm" onClick={() => navigator.clipboard.writeText(JSON.stringify(JSON.parse(props.agent_Config || '{}'), null, 2))}>
                      Copy
                    </Button>
                  </div>
                )}
                {activeTab === "comments" && (
                  <div className="space-y-4">
                    <div className="space-y-2">
                      <h4 className="text-sm font-medium">Comments (0)</h4>
                      <div className="text-sm text-muted-foreground">No comments yet</div>
                    </div>
                    <Textarea
                      placeholder="Add a comment..."
                      className="w-full text-xs"
                      rows={2}
                      value={commentText}
                      onChange={(e) => setCommentText(e.target.value)}
                    />
                    <Button size="sm" onClick={() => setShowCommentDialog(true)}>Submit Comment</Button>
                    
                    {/* Comment dialog */}
                    <Dialog open={showCommentDialog} onOpenChange={setShowCommentDialog}>
                      <DialogContent className="sm:max-w-md">
                        <DialogHeader>
                          <DialogTitle>Confirm to submit comment</DialogTitle>
                        </DialogHeader>
                        <div className="py-4">
                          <p className="text-sm text-muted-foreground mb-2">Are you sure to submit the following comment?</p>
                          <div className="bg-secondary p-3 rounded-md text-sm">
                            {commentText || "No comment content"}
                          </div>
                        </div>
                        <DialogFooter className="sm:justify-between">
                          <DialogClose asChild>
                            <Button type="button" variant="secondary">
                              Cancel
                            </Button>
                          </DialogClose>
                          <Button 
                            type="button"
                            onClick={() => {
                              // Add submit comment logic here
                              alert("Comment submitted: " + commentText);
                              setCommentText("");
                              setShowCommentDialog(false);
                            }}
                          >
                            Confirm
                          </Button>
                        </DialogFooter>
                      </DialogContent>
                    </Dialog>
                  </div>
                )}
              </div>
            </div>
          </div>
        </CardContent>
      )}
      
      {/* Share dialog */}
      <Dialog open={showShareDialog} onOpenChange={setShowShareDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Share to Social Media</DialogTitle>
          </DialogHeader>
          <div className="py-4">
            <Textarea 
              value={shareText} 
              onChange={(e) => setShareText(e.target.value)}
              className="mb-4 text-xs"
              placeholder="Write something..."
            />
            <div className="flex justify-center gap-4">
              <Button onClick={() => handleShare('twitter')} className="flex items-center gap-2 bg-[#1DA1F2] hover:bg-[#1a94e0]">
                <Twitter className="h-4 w-4" />
                Twitter
              </Button>
              <Button onClick={() => handleShare('facebook')} className="flex items-center gap-2 bg-[#4267B2] hover:bg-[#3b5998]">
                <Facebook className="h-4 w-4" />
                Facebook
              </Button>
            </div>
          </div>
          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="secondary">
                Cancel
              </Button>
            </DialogClose>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

// Tab button component
function TabButton({ isActive, onClick, children }) {
  return (
    <button 
      className={`px-4 py-2 ${isActive ? "border-b-2 border-primary font-medium" : "text-muted-foreground"}`}
      onClick={onClick}
    >
      {children}
    </button>
  );
}